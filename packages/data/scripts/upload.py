"""Build the benchmark zips and the dataset card, and upload them to Hugging Face.

    python scripts/upload.py all --root <folder with the benchmark folders>
    python scripts/upload.py casablanca masc --root <folder>
    python scripts/upload.py all --root <folder> --build-only    # no upload

A benchmark folder holds clip<N>/audio.* + clip<N>/transcription.txt and an
optional manifest.csv. Every manifest column ends up in that sample's metadata,
so adding a column is all it takes to add a property. Titles, licences and
other benchmark-level text live in benchmarks.json next to this script.

Needs ffprobe, `pip install -e "packages/data[upload]"`, and an HF_TOKEN with
write access (from the environment or the repo's .env file).
"""
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from asr_utils.data.data import REPO_ID

REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG = Path(__file__).with_name("benchmarks.json")
AUDIO_SUFFIXES = {".wav", ".mp3", ".flac", ".ogg", ".m4a"}
# clip is our own folder name; source_audio is a path on the machine that built the set
SKIP_COLUMNS = {"clip", "source_audio"}


def resolve_audio(path: Path) -> Path:
    """The real file behind `path`. A link written on another system ("/home/x/a.wav"
    inside a disk mounted at /mnt/wsl) is looked up under the mount point."""
    if path.exists() or not path.is_symlink():
        return path
    target = Path(os.readlink(path))
    if target.is_absolute():
        for parent in path.absolute().parents:
            candidate = parent / target.relative_to("/")
            if candidate.is_file():
                return candidate
    raise FileNotFoundError(f"{path} links to {target}, which doesn't exist")


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=sample_rate:format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    return {"duration": float(info["format"]["duration"]), "sample_rate": int(info["streams"][0]["sample_rate"])}


def read_samples(folder: Path) -> list:
    """One dict per clip, in clip-number order. Fails on any missing audio or text."""
    rows = {}
    if (folder / "manifest.csv").is_file():
        with (folder / "manifest.csv").open(encoding="utf-8-sig", newline="") as f:
            rows = {r["clip"]: r for r in csv.DictReader(f)}
    clips = sorted((p for p in folder.iterdir() if re.fullmatch(r"clip\d+", p.name)), key=lambda p: int(p.name[4:]))
    if not clips:
        raise ValueError(f"no clip<N> folders in {folder}")
    samples, problems = [], []
    for clip in clips:
        audio = [p for p in clip.iterdir() if p.suffix.lower() in AUDIO_SUFFIXES]
        text_file = clip / "transcription.txt"
        text = text_file.read_text(encoding="utf-8").strip() if text_file.is_file() else ""
        if len(audio) != 1 or not text:
            problems.append(f"{clip.name}: {len(audio)} audio files, {'has' if text else 'no'} text")
            continue
        if rows and clip.name not in rows:
            problems.append(f"{clip.name}: not in manifest.csv")
            continue
        metadata = {("original_name" if k == "source_id" else k): v
                    for k, v in rows.get(clip.name, {}).items() if k not in SKIP_COLUMNS and v}
        samples.append({"audio": f"{clip.name}/{audio[0].name}", "text": text, "metadata": metadata,
                        "file": resolve_audio(audio[0])})
    problems += [f"{c}: in manifest.csv but has no folder" for c in rows if not (folder / c).is_dir()]
    if problems:
        raise ValueError(f"{folder.name}: {len(problems)} bad clips\n  " + "\n  ".join(problems[:20]))
    return samples


def summarize(samples: list) -> dict:
    """Computed benchmark metadata: sample count, hours, clip lengths, subsets."""
    durations = [s["duration"] for s in samples]
    out = {
        "samples": len(samples),
        "hours": round(sum(durations) / 3600, 2),
        "mean_seconds": round(sum(durations) / len(durations), 2),
        "min_seconds": round(min(durations), 2),
        "max_seconds": round(max(durations), 2),
        "sample_rates": {str(k): v for k, v in sorted(Counter(s["sample_rate"] for s in samples).items())},
    }
    subsets = {}
    for s in samples:
        if s["metadata"].get("subset"):
            part = subsets.setdefault(s["metadata"]["subset"], {"samples": 0, "hours": 0.0})
            part["samples"] += 1
            part["hours"] += s["duration"] / 3600
    if len(subsets) > 1:
        out["subsets"] = {k: {"samples": v["samples"], "hours": round(v["hours"], 2)}
                          for k, v in sorted(subsets.items())}
    return out


def write_zip(samples: list, path: Path) -> str:
    """Zip the clips plus samples.json; returns the zip's SHA-256. Fixed timestamps
    and order, so unchanged data always gives the same file."""
    def entry(name):
        return zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))

    with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as z:
        listing = [{k: s[k] for k in ("audio", "text", "metadata")} for s in samples]
        z.writestr(entry("samples.json"), json.dumps(listing, ensure_ascii=False, indent=1))
        for s in samples:
            z.writestr(entry(s["audio"]), s["file"].read_bytes())
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def build(name: str, config: dict, root: Path, out: Path) -> dict:
    samples = read_samples(root / config["folder"])
    with ThreadPoolExecutor() as pool:
        for s, info in zip(samples, pool.map(lambda s: probe(s["file"]), samples)):
            s.update(info)
            if s["metadata"]:
                s["metadata"]["duration_seconds"] = round(info["duration"], 2)
    digest = write_zip(samples, out / f"{name}.zip")
    return {"zip_sha256": digest, "metadata": {**config["metadata"], **summarize(samples)}}


# ── Dataset card ──────────────────────────────────────────────────────────────

INK, MUTED, GRID, BAR = "#191919", "#666666", "#e4e4e4", "#257de0"


def bar_chart(panels: list, path: Path) -> None:
    """Horizontal bars, one panel per (title, {label: value}, number format)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams["font.family"] = "DejaVu Sans"
    rows = max(len(values) for _, values, _ in panels)
    fig, axes = plt.subplots(1, len(panels), figsize=(5.2 * len(panels), 0.42 * rows + 0.9),
                             squeeze=False, facecolor="white")
    for ax, (title, values, fmt) in zip(axes[0], panels):
        labels, numbers = list(values), list(values.values())
        ax.barh(labels, numbers, height=0.5, color=BAR, zorder=2)
        ax.invert_yaxis()
        ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
        for i, n in enumerate(numbers):
            ax.annotate(fmt.format(n), (n, i), xytext=(5, 0), textcoords="offset points",
                        va="center", fontsize=9, color=INK)
        ax.set_xlim(0, max(numbers) * 1.18)
        ax.set_xticks([])
        ax.tick_params(axis="y", length=0, labelsize=9.5, labelcolor=MUTED)
        for side in ("top", "right", "bottom"):
            ax.spines[side].set_visible(False)
        ax.spines["left"].set_color(GRID)
    fig.tight_layout(w_pad=3)
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)


def write_card(index: dict, out: Path) -> list:
    """README.md plus its charts, all generated from the index. Returns the file names."""
    meta = {name: entry["metadata"] for name, entry in index.items()}
    by_hours = sorted(meta, key=lambda n: -meta[n]["hours"])
    files = ["overview.png"]
    bar_chart([("Hours of audio", {n: meta[n]["hours"] for n in by_hours}, "{:.2f}"),
               ("Number of samples", {n: meta[n]["samples"] for n in by_hours}, "{:,}")], out / files[0])

    total_samples = sum(m["samples"] for m in meta.values())
    lines = [
        "---", "pretty_name: Nabrah ASR benchmarks", "language:", "- ar", "license: other",
        "license_name: mixed", "task_categories:", "- automatic-speech-recognition", "viewer: false", "---", "",
        "# Nabrah ASR benchmarks", "",
        f"{len(meta)} Arabic speech recognition benchmarks, **{total_samples:,} samples** and "
        f"**{sum(m['hours'] for m in meta.values()):.1f} hours** of audio. Evaluation only. "
        "Audio and transcriptions are the originals, not re-encoded and not normalized.", "",
        "![Hours and samples per benchmark](overview.png)", "",
        "| Benchmark | Samples | Hours | Mean clip | Shortest | Longest | Licence |",
        "|---|--:|--:|--:|--:|--:|---|",
    ]
    for n in by_hours:
        m = meta[n]
        lines.append(f"| [{n}](#{n}) | {m['samples']:,} | {m['hours']:.2f} | {m['mean_seconds']:.1f} s | "
                     f"{m['min_seconds']:.1f} s | {m['max_seconds']:.1f} s | {m.get('license', 'not documented')} |")
    lines += ["", "**Each benchmark keeps its own licence.** Read it before sharing this data with anyone.", "",
              "## Use", "", "```python", "from asr_utils.data import asr_data", "",
              'asr_data("casablanca")          # one', 'asr_data("casablanca", "masc")  # several',
              'asr_data("all")                 # everything', "```", "",
              "Each benchmark comes back as `{\"metadata\": {...}, \"data\": [{\"audio_path\", \"text\", \"metadata\"}, ...]}`.",
              ""]
    for n in by_hours:
        m = meta[n]
        lines += [f"## {n}", ""]
        if not m.get("title"):
            lines += ["No descriptive metadata yet.", ""]
        else:
            lines += [f"**{m['title']}.** {m['description']}", "", "| | |", "|---|---|"]
            source = m.get("source", "")
            details = {"Language": m.get("language"),
                       "Source": f"<{source}>" if source.startswith("http") else source,
                       "Licence": m.get("license") and f"{m['license']}. {m['license_notes']}",
                       "Citation": m.get("citation")}
            lines += [f"| {k} | {v} |" for k, v in details.items() if v]     # unknown fields are left out
        rates = ", ".join(f"{int(r) / 1000:g} kHz ({c:,})" for r, c in m["sample_rates"].items())
        lines += [f"| Sample rates | {rates} |", ""] if m.get("title") else [f"Sample rates: {rates}.", ""]
        if m.get("subsets"):
            chart = f"{n}_subsets.png"
            files.append(chart)
            parts = sorted(m["subsets"].items(), key=lambda kv: -kv[1]["hours"])
            bar_chart([("Hours by subset", {k: v["hours"] for k, v in parts}, "{:.2f}"),
                       ("Samples by subset", {k: v["samples"] for k, v in parts}, "{:,}")], out / chart)
            lines += [f"![{n} subsets]({chart})", "", "| Subset | Samples | Hours |", "|---|--:|--:|"]
            lines += [f"| {k} | {v['samples']:,} | {v['hours']:.2f} |" for k, v in parts] + [""]
    (out / "README.md").write_text("\n".join(lines), encoding="utf-8")
    return files + ["README.md"]


# ── Upload ────────────────────────────────────────────────────────────────────

def read_token() -> str:
    env = REPO_ROOT / ".env"
    found = re.search(r"^\s*HF_TOKEN\s*=\s*[\"']?([^\s\"'#]+)", env.read_text(encoding="utf-8"), re.M) if env.is_file() else None
    token = os.environ.get("HF_TOKEN") or (found and found.group(1))
    if not token:
        sys.exit("no HF_TOKEN in the environment or in .env")
    return token


def published_index(api) -> dict:
    """The index already on the Hub, so uploading one benchmark keeps the others."""
    if not api.repo_exists(REPO_ID, repo_type="dataset"):
        return {}
    if not api.repo_info(REPO_ID, repo_type="dataset").private:
        sys.exit(f"{REPO_ID} is PUBLIC. Make it private before uploading.")
    if not api.file_exists(REPO_ID, "metadata.json", repo_type="dataset"):
        return {}
    path = api.hf_hub_download(REPO_ID, "metadata.json", repo_type="dataset")
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="+", choices=[*config, "all"], metavar="name", help=f"{', '.join(config)}, or all")
    parser.add_argument("--root", type=Path, required=True, help="folder holding the benchmark folders")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "temp" / "asr-data-build", help="where to build")
    parser.add_argument("--build-only", action="store_true", help="build the files, upload nothing")
    args = parser.parse_args()
    names = list(config) if "all" in args.names else args.names

    api, old = None, {}
    if not args.build_only:
        from huggingface_hub import HfApi
        api = HfApi(token=read_token())
        old = published_index(api)      # also fails early on a bad token

    args.out.mkdir(parents=True, exist_ok=True)
    index = dict(old)
    for name in names:
        index[name] = build(name, config[name], args.root, args.out)
        m = index[name]["metadata"]
        print(f"{name}: {m['samples']:,} samples, {m['hours']} hours", flush=True)
    (args.out / "metadata.json").write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    files = ["metadata.json", *write_card(index, args.out)]
    files += [f"{n}.zip" for n in names if index[n]["zip_sha256"] != old.get(n, {}).get("zip_sha256")]
    if args.build_only:
        print(f"built in {args.out}, nothing uploaded")
        return
    api.create_repo(REPO_ID, repo_type="dataset", private=True, exist_ok=True)
    api.upload_folder(repo_id=REPO_ID, repo_type="dataset", folder_path=args.out, allow_patterns=files,
                      commit_message=f"Update {', '.join(names)}")
    print(f"uploaded {', '.join(files)} to https://huggingface.co/datasets/{REPO_ID}")


if __name__ == "__main__":
    main()
