# asr-normalization

Cleans Arabic/English ASR transcripts, so that a reference and a model output that
say the same thing become the same text. No dependencies.

```
pip install "git+https://github.com/MagdiWaleed/asr-utils.git@normalization-v5.0.0#subdirectory=packages/normalization"
```

```python
from asr_utils.normalization import normalize_text, normalize_numbers

normalize_text("انشاء الله نوصل الساعة خمسة و نص")
# -> 'ان شاء الله نوصل الساعة 5 ونص'
normalize_numbers("ثلاثمائة وخمسين")
# -> '350'
```

To score a model, use `score_wer` from [`asr-metrics`](../metrics/README.md). It
normalizes for you, so give it the raw text.

## What it does

| | Before | After |
|---|---|---|
| Joined words | انشاء الله، مافي مشكلة | ان شاء الله ما في مشكلة |
| Separate و | محمد و علي | محمد وعلي |
| Numbers | خمسة وعشرين ألف | 25000 |
| Digits | ٢٠٢٦ | 2026 |
| Letters | أحمد إلى آخره | احمد الى اخره |
| Persian and dialect letters | پيتزا و ڤيديو | بيتزا وفيديو |
| Diacritics | كِتَابٌ | كتاب |
| Punctuation | مرحبا،كيف الحال؟ | مرحبا كيف الحال |
| Sound labels | نعم [music] طيب (ضحك) | نعم طيب |
| English | Hello, World! | hello world |

`ة` is kept, because training text should keep the correct spelling.

## Options

| Parameter | Default | What it does |
|---|---|---|
| `enable_punc` | `None` | Punctuation to keep, like `["؟", "،"]` |
| `eot_token` | `None` | An end-of-turn marker to protect, like `"<eot>"` |
| `enable_special_tokens` | `None` | Other tags to keep, like `["<noise>"]` |
| `map_letters` | `MAP_LETTERS` | Letters to fold. Pass `{**MAP_LETTERS, "ة": "ه"}` to add one, `{}` to turn it off |
| `keep_percent` | `False` | Keep `%` on a number |
| `keep_time_colon` | `False` | Keep `:` in a clock time |
| `attach_waw` | `True` | Join a separate `و` to the next word |
| `map_words` | `MAP_WORDS` | Joined words to separate. Pass `{**MAP_WORDS, "قاللك": "قال لك"}` to add one, `{}` to turn it off |

Every option with its real output is in [`example.md`](example.md), or run
[`example.py`](example.py).

## Not handled

- Joined dialect verbs, like "اسويلك" for "اسوي لك". There are too many to list.
- Most fractions, and ordinals.

Changes per version are in [`versions/`](versions).
