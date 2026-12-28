# asr-utils

Reusable utilities for automatic speech-recognition (ASR) projects.
Each category is its own installable package with its own version, but
all import from one shared namespace: `asr_utils.<category>`.

```
packages/
  normalization/         asr-normalization       v5.0.0
  metrics/               asr-metrics             v4.0.0
  data/                  asr-data                v0.1.0
  noise_simulation/      asr-noise-simulation    (skeleton, no code yet)
```

## Install

Copy the one you want.

**normalization**: clean transcripts

```
pip install "git+https://github.com/MagdiWaleed/asr-utils.git@normalization-v5.0.0#subdirectory=packages/normalization"
```

**metrics**: score a model (`score_wer` needs normalization, so this installs both)

```
pip install "git+https://github.com/MagdiWaleed/asr-utils.git@metrics-v4.0.0#subdirectory=packages/metrics" "git+https://github.com/MagdiWaleed/asr-utils.git@normalization-v5.0.0#subdirectory=packages/normalization"
```

**metrics only**: just `calculate_wer` and `calculate_cer`

```
pip install "git+https://github.com/MagdiWaleed/asr-utils.git@metrics-v4.0.0#subdirectory=packages/metrics"
```

**data**: our benchmarks (needs access to the private Hugging Face repo)

```
pip install "git+https://github.com/MagdiWaleed/asr-utils.git@data-v0.1.0#subdirectory=packages/data"
```

**everything**

```
pip install "git+https://github.com/MagdiWaleed/asr-utils.git@normalization-v5.0.0#subdirectory=packages/normalization" "git+https://github.com/MagdiWaleed/asr-utils.git@metrics-v4.0.0#subdirectory=packages/metrics" "git+https://github.com/MagdiWaleed/asr-utils.git@data-v0.1.0#subdirectory=packages/data"
```

They share the `asr_utils` namespace, so they install side by side without conflict.
Use `@main` instead of a tag to follow the latest code.

| Package | What it does | Needs |
|---|---|---|
| [normalization](packages/normalization/README.md) | Cleans Arabic/English transcripts: spelling, spacing, numbers, punctuation | nothing |
| [metrics](packages/metrics/README.md) | WER, CER, and a full scoring report | nothing; `score_wer` needs `asr-normalization` 4.0.0 or later |
| [data](packages/data/README.md) | Loads our ASR benchmarks | access to our private Hugging Face repo |

## Quick start

```python
from asr_utils.normalization import normalize_text

normalize_text("انشاء الله نوصل الساعة خمسة و نص")
# -> 'ان شاء الله نوصل الساعة 5 ونص'

from asr_utils.metrics import score_wer

result = score_wer(["منذ البدايه", "كلام غير واضح"], ["منذ البداية", "كلام"])
result.leaderboard_wer, result.fair_wer, result.combined_wer
# -> (0.6, 0.0, 0.0)
result.exception[0].reason
# -> 'unclear'
```

## Scoring

See [SCORING.md](SCORING.md) for how to score Arabic ASR fairly, and the known
problems in the public benchmarks. Scores made with different major versions of
normalization or metrics can't be compared, so rescore every model with the same ones.

## Add a new category

```
packages/<name>/
  pyproject.toml            # name="asr-<name>", version="0.1.0", packages=["src/asr_utils"]
  src/asr_utils/<name>/__init__.py
  README.md
  versions/
  tests/
```

No `src/asr_utils/__init__.py` file, that absence is what makes it a
namespace package so every category's distribution can share the
`asr_utils` import root without stepping on each other.

## Version history

Each package keeps a `versions/<version>.md` per release, documenting
what changed since the previous version (e.g.
`packages/normalization/versions/4.0.0.md`). Check there before
upgrading a pin, breaking changes are called out explicitly.

## Release a package

Use the `/update` skill: `/update <package> <major|minor|patch|x.y.z>`.
It bumps `pyproject.toml`, writes the `versions/<version>.md` entry
from the actual diff, runs the package's tests, commits, then asks
before tagging and pushing.

Manually, the same shape:

```
git tag normalization-v5.0.1
git push origin normalization-v5.0.1
```

Only that package's tag changes, other packages stay pinned to their own tags.
