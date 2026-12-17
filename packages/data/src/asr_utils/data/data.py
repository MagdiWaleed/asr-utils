import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Dict

from huggingface_hub import hf_hub_download

REPO_ID = "MagdiWaleedMohamed/nabrah-asr-data-1.0.0"


def _cache_dir() -> Path:
    return Path(os.environ.get("ASR_DATA_CACHE") or Path.home() / ".cache" / "asr_utils_data")


def _load_index() -> dict:
    """metadata.json from the repo: {name: {"zip_sha256": ..., "metadata": {...}}}."""
    path = hf_hub_download(REPO_ID, "metadata.json", repo_type="dataset")
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _fetch(name: str, zip_sha256: str) -> Path:
    """Folder holding the extracted benchmark, downloaded only if it isn't there yet.

    The folder name carries the zip's hash, so an updated benchmark is
    downloaded again and an unchanged one never is.
    """
    cache = _cache_dir()
    target = cache / f"{name}-{zip_sha256[:12]}"
    if target.is_dir():
        return target
    cache.mkdir(parents=True, exist_ok=True)
    downloads = cache / "downloads"
    archive = Path(hf_hub_download(REPO_ID, f"{name}.zip", repo_type="dataset", local_dir=downloads))
    # Extract next to the target and rename at the end, so an interrupted
    # extraction is never mistaken for a complete benchmark.
    partial = Path(tempfile.mkdtemp(prefix=f"{name}-partial-", dir=cache))
    try:
        with zipfile.ZipFile(archive) as z:
            z.extractall(partial)
        partial.rename(target)
    except OSError:
        if not target.is_dir():     # another process may have finished first
            raise
    finally:
        shutil.rmtree(partial, ignore_errors=True)
    archive.unlink(missing_ok=True)     # the extracted copy is enough
    return target


def asr_data(*names: str) -> Dict[str, dict]:
    """Load one or more ASR benchmarks.

    The repo is private: set HF_TOKEN or run `hf auth login` first. Each
    benchmark is downloaded the first time it's asked for, then read from the
    local cache (~/.cache/asr_utils_data, or $ASR_DATA_CACHE).

    Args:
        *names: benchmark names, e.g. asr_data("casablanca", "masc"), or
            asr_data("all") for every benchmark in the repo.

    Returns:
        {name: {"metadata": {...},
                "data": [{"audio_path": str, "text": str, "metadata": {...}}, ...]}}
        `text` is the raw transcription; run normalize_text on it before scoring.

    Raises:
        ValueError: no name given, or a name that isn't in the repo.
    """
    if not names:
        raise ValueError('give at least one benchmark name, or "all"')
    index = _load_index()
    if "all" in names:
        names = tuple(index)
    unknown = [n for n in names if n not in index]
    if unknown:
        raise ValueError(f"unknown benchmark {unknown}, available: {sorted(index)}")

    result = {}
    for name in names:
        folder = _fetch(name, index[name]["zip_sha256"])
        samples = json.loads((folder / "samples.json").read_text(encoding="utf-8"))
        result[name] = {
            "metadata": index[name]["metadata"],
            "data": [
                {"audio_path": str(folder / s["audio"]), "text": s["text"], "metadata": s["metadata"]}
                for s in samples
            ],
        }
    return result
