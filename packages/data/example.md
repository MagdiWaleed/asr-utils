# asr-data usage

## Function signature

```python
def asr_data(*names: str) -> Dict[str, dict]: ...
```

Returns `{name: {"metadata": {...}, "data": [{"audio_path", "text", "metadata"}, ...]}}`.
The repo is private: set `HF_TOKEN` or run `hf auth login` first.

## One benchmark

```python
from asr_utils.data import asr_data

data = asr_data("common_voice_ar")
list(data)
# -> ['common_voice_ar']
len(data["common_voice_ar"]["data"])
# -> 10508
```

## Benchmark metadata

```python
metadata = data["common_voice_ar"]["metadata"]
metadata["title"]
# -> Common Voice 25.0 Arabic (test)
metadata["samples"], metadata["hours"]
# -> 10508 12.67
```

## One sample

`audio_path` is a real file on disk, `text` is the raw transcription.

```python
sample = data["common_voice_ar"]["data"][0]
sorted(sample)
# -> ['audio_path', 'metadata', 'text']
Path(sample["audio_path"]).is_file()
# -> True
sample["text"]
# -> كان سامي مدرّسا بالفطرة.
sample["metadata"]
# -> {'original_name': 'common_voice_ar_24257230.mp3', 'subset': 'Arabic (multi-regional, scripted)', 'duration_seconds': 7.6}
```

## Several benchmarks

`asr_data("all")` returns every one.

```python
{name: len(b["data"]) for name, b in asr_data("common_voice_ar", "internal").items()}
# -> {'common_voice_ar': 10508, 'internal': 28}
```

## Unknown name

```python
asr_data("nope")
# -> ValueError: unknown benchmark ['nope'], available: ['casablanca', 'common_voice_ar', 'internal', 'masc', 'mgb2', 'sada', 'telephony']
```
