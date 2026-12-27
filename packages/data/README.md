# asr-data

Load our ASR benchmarks from one private Hugging Face dataset repo.

```python
from asr_utils.data import asr_data

asr_data("casablanca")            # one
asr_data("casablanca", "masc")    # several
asr_data("all")                   # everything, about 8 GB
```

Available: `casablanca`, `common_voice_ar`, `masc`, `mgb2`, `internal`, `telephony`.

```python
{
  "casablanca": {
    "metadata": {"title": ..., "source": ..., "license": ..., "samples": 6818, "hours": 7.85, "subsets": {...}, ...},
    "data": [
      {"audio_path": ".../clip1/audio.wav", "text": "...",
       "metadata": {"original_name": ..., "subset": ..., "duration_seconds": ...}},
    ],
  },
}
```

The repo is private, so set `HF_TOKEN` or run `hf auth login` first. Files are
cached in `~/.cache/asr_utils_data` (change it with `ASR_DATA_CACHE`). `text` is
the raw transcription: run `normalize_text` on it before scoring.

## Update the data

```
pip install -e "packages/data[upload]"
python packages/data/scripts/upload.py casablanca --root <folder with the benchmark folders>
```

Needs `ffprobe` and an `HF_TOKEN` with write access, in the environment or `.env`.
Add `--build-only` to build the files and look at the card without uploading.

- **Sample properties:** add a column to the benchmark's `manifest.csv`.
- **Benchmark description, source, licence:** edit `scripts/benchmarks.json`.
- **A new benchmark:** add it to `scripts/benchmarks.json`. Its folder needs
  `clip<N>/audio.*` and `clip<N>/transcription.txt`; `manifest.csv` is optional.

Hours, sample counts, subsets and the card's charts are computed on every run.
