# asr-data

Load our ASR benchmarks from one private Hugging Face dataset repo.

```
pip install "git+https://github.com/MagdiWaleed/asr-utils.git@data-v0.1.0#subdirectory=packages/data"
```

```python
from asr_utils.data import asr_data

asr_data("casablanca")            # one
asr_data("casablanca", "masc")    # several
asr_data("all")                   # everything, about 10 GB
```

Available: `casablanca`, `common_voice_ar`, `masc`, `mgb2`, `internal`, `telephony`, `sada`.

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
the raw transcription. More in [`example.md`](example.md).

## Score a model

Give `score_wer` from [`asr-metrics`](../metrics/README.md) the raw text, it
normalizes both sides itself:

```python
from asr_utils.data import asr_data
from asr_utils.metrics import score_wer

samples = asr_data("casablanca")["casablanca"]["data"]
outputs = [my_model(s["audio_path"]) for s in samples]

result = score_wer(
    [s["text"] for s in samples],
    outputs,
    ids=[clip_id(s["metadata"]["original_name"]) for s in samples],
    durations=[s["metadata"]["duration_seconds"] for s in samples],
)
result.fair_wer
```

`ids` lets it leave out known broken references. Our names differ a little from the
public clip IDs in `common_voice_ar` (".mp3") and `casablanca` (country first), so:

```python
import re

def clip_id(name):
    return re.sub(r"^[A-Za-z]+_(?=\d+_\d+$)|\.mp3$", "", name)
```

`masc` names don't match the public IDs, so its one listed clip isn't found. Leave
`ids` out for `internal` and `telephony`, they have no public IDs.

`sada` is already normalized (ة is written as ه), so `calculate_wer` on its own would
count a correct ة as an error. `score_wer` doesn't.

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
- **An annotated export** from our annotation platform: make that folder with
  `scripts/import_annotations.py <export> <folder>`, which keeps approved clips
  only. The `/add-annotated-dataset` skill does the whole job.

Hours, sample counts, subsets and the card's charts are computed on every run.
