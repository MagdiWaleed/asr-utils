"""Turn an annotation platform export into a benchmark folder that upload.py can read.

    python scripts/import_annotations.py <export folder> <benchmark folder> [--metadata original.csv]

The export (the platform's "Download ZIP", unzipped) holds clip<N>/clip.wav + clip<N>/info.json.
Only finished clips are kept, with the text the annotator settled on:

    approved_ground_truth            the reference was right
    approved_model_output            the model was right
    approved_modified_transcription  the annotator's own edit

Ignored, skipped and unfinished clips are left out, and so are approved clips whose text is empty.
Clip numbers don't change. Writes clip<N>/{audio.wav,transcription.txt} and a manifest.csv with
each clip's status, plus the columns of --metadata, a CSV with a `clip` column (name the original
ID `source_id`). Annotator names and emails are never copied. The export is only read.
"""
import argparse
import csv
import json
import os
import shutil
import sys
from collections import Counter
from pathlib import Path

TEXT_FIELD = {"approved_ground_truth": "ground_truth",
              "approved_model_output": "transcription",
              # The edit box is also filled on other approvals, so it only counts here.
              "approved_modified_transcription": "edited_transcription"}


def read_export(export: Path) -> tuple:
    """({clip: (status, text)}, {reason: [clips left out]}) in clip-number order."""
    kept, left_out = {}, {}
    folders = [f.parent for f in export.glob("clip*/info.json")]
    if not folders:
        sys.exit(f"no clip<N>/info.json in {export}")
    for folder in sorted(folders, key=lambda p: int(p.name[4:])):
        record = json.loads((folder / "info.json").read_text(encoding="utf-8"))["record"]
        state = record["state"]
        text = " ".join((record.get(TEXT_FIELD.get(state)) or "").split())
        reason = (state if state not in TEXT_FIELD else "approved, but the text is empty" if not text
                  else "no clip.wav" if not (folder / "clip.wav").is_file() else None)
        if reason:
            left_out.setdefault(reason, []).append(folder.name)
        else:
            kept[folder.name] = (state, text)
    return kept, left_out


def read_metadata(path: Path, clips) -> tuple:
    """({clip: row}, columns). Every kept clip must have a row."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        columns = [c for c in reader.fieldnames if c != "clip"]
        rows = {r["clip"]: r for r in reader}
    missing = [c for c in clips if c not in rows]
    if missing:
        sys.exit(f"{len(missing)} clips are not in {path}: {missing[:5]}")
    return rows, columns


def link_or_copy(source: Path, target: Path) -> None:
    try:
        os.link(source, target)         # same disk: instant, takes no extra space
    except OSError:
        shutil.copyfile(source, target)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export", type=Path, help="unzipped export, only read")
    parser.add_argument("out", type=Path, help="benchmark folder to create")
    parser.add_argument("--metadata", type=Path, help="CSV of extra sample properties, keyed by clip")
    args = parser.parse_args(argv)
    if args.out.exists():
        sys.exit(f"{args.out} already exists, move it away first")

    kept, left_out = read_export(args.export)
    rows, columns = read_metadata(args.metadata, kept) if args.metadata else ({}, [])
    for clip, (_, text) in kept.items():
        (args.out / clip).mkdir(parents=True)
        link_or_copy(args.export / clip / "clip.wav", args.out / clip / "audio.wav")
        (args.out / clip / "transcription.txt").write_text(text + "\n", encoding="utf-8")
    if kept:
        with (args.out / "manifest.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["clip", *columns, "status"])
            w.writerows([c, *(rows[c][k] for k in columns), status] for c, (status, _) in kept.items())

    print(f"kept {len(kept):,} of {len(kept) + sum(map(len, left_out.values())):,} clips -> {args.out}")
    for status, n in Counter(status for status, _ in kept.values()).most_common():
        print(f"  {status}: {n:,}")
    for reason, clips in left_out.items():
        print(f"left out, {reason}: {len(clips):,} ({', '.join(clips[:5])}{', ...' if len(clips) > 5 else ''})")


if __name__ == "__main__":
    main()
