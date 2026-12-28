# asr-normalization usage

## Function signatures

```python
def normalize_text(
    text: str,
    enable_punc: List[str] = None,
    eot_token: str = None,
    enable_special_tokens: List[str] = None,
    map_letters: Dict[str, str] = MAP_LETTERS,
    keep_percent: bool = False,
    keep_time_colon: bool = False,
    attach_waw: bool = True,
    map_words: Dict[str, str] = MAP_WORDS,
) -> str: ...

def normalize_numbers(text: str) -> str: ...
```

`MAP_LETTERS` (the `map_letters` default, also importable directly):

```python
{'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ٲ': 'ا', 'ٳ': 'ا'}
```

## Basic normalization

```python
from asr_utils.normalization import normalize_text, normalize_numbers

normalize_text("Hello, World! I have twenty three books.")
# -> 'hello world i have 23 books'
```

## enable_punc — keep chosen punctuation instead of stripping it all

```python
normalize_text("Hello, World!", enable_punc=[",", "!"])
# -> 'hello, world!'
```

## eot_token — protect an end-of-turn marker through normalization

No `eot_token` given: no protection at all, `"<eot>"` is just another tag
and gets stripped like any other:

```python
normalize_text("hello <eot> world")
# -> 'hello world'
```

Only the exact token you pass is protected, whatever it looks like:

```python
normalize_text("hello <eot> world", eot_token="<eot>")
# -> 'hello <eot> world'
normalize_text("hello <turn_end> world", eot_token="<turn_end>")
# -> 'hello <turn_end> world'
```

## enable_special_tokens — keep extra tags alongside the eot marker

Every other `<...>` tag gets stripped entirely:

```python
normalize_text("<noise> hello <junk> world <eot>", eot_token="<eot>", enable_special_tokens=["<noise>"])
# -> '<noise> hello world <eot>'
```

## map_letters — override the Arabic letter-fold mapping

**Add** a mapping on top of the default:

```python
from asr_utils.normalization import MAP_LETTERS

normalize_text("مدرسة", map_letters={**MAP_LETTERS, "ة": "ه"})
# -> 'مدرسه'
```

**Remove** a mapping (drop `أ`, so it no longer folds to `ا`):

```python
removed = {k: v for k, v in MAP_LETTERS.items() if k != "أ"}
normalize_text("آمن أحمد", map_letters=removed)
# -> 'امن أحمد'   ("آ" still folds, "أ" no longer does)
```

**Remove all** folding (empty dict, not `None`, an empty override still
takes effect):

```python
normalize_text("آمن أحمد", map_letters={})
# -> 'آمن أحمد'   (nothing folded)
```

## normalize_numbers — standalone Arabic/English number-word conversion

```python
normalize_numbers("ثلاثمائة وخمسين")
# -> '350'
normalize_numbers("مائة ألف")
# -> '100000'
```

A whole compound before a multiplier is multiplied together:

```python
normalize_numbers("خمسة وعشرين ألف")
# -> '25000'
```

Dialect spellings, a digit string before a multiplier, and "ونص" after one:

```python
normalize_numbers("تلات تلاف وخمستاشر")
# -> '3015'
normalize_numbers("3.5 مليون")
# -> '3500000'
normalize_numbers("مليون ونص")
# -> '1500000'
```

Context rules: words that aren't numbers in context stay words
("أحد" counts only before a tens word, "كل واحد" is "everyone"):

```python
normalize_numbers("لا أحد يعرف كل واحد")
# -> 'لا أحد يعرف كل واحد'
normalize_numbers("أحد عشر")
# -> '11'
```

## Tanwin and decimals in normalize_text

Tanwin on an ordinary word folds to a plain alif instead of truncating
it, and a decimal point survives even though "." isn't enabled punctuation:

```python
normalize_text("شكراً جداً، السعر 2.75 دولار.")
# -> 'شكرا جدا السعر 2.75 دولار'
```

## Percent and clock times in normalize_text

Both are stripped by default, because an ASR model says "في المية" rather
than emitting the symbol. `keep_percent` keeps a "%" that belongs to a
number, glued to it and always in the same order ("٪٥٠", "%50", "50 %" all
become "50%"); `keep_time_colon` keeps a ":" between digits like a decimal
point. A "%" not bound to a number, and a colon outside digits, are still
stripped:

```python
normalize_text("نسبة ٥٠٪ الساعة 6:00 مساء")
# -> 'نسبة 50 الساعة 6 00 مساء'
normalize_text("نسبة ٥٠٪ الساعة 6:00 مساء", keep_percent=True, keep_time_colon=True)
# -> 'نسبة 50% الساعة 6:00 مساء'
```

Passing `":"` in `enable_punc` keeps every colon instead, and a clock colon
gets no space after it:

```python
normalize_text("قال: نعم الساعة 6:00", enable_punc=[":"])
# -> 'قال: نعم الساعة 6:00'
```

## Spacing — separate و, and words written joined

A separate "و" joins the next word, and words often written joined are
separated, so a missing or extra space doesn't count as an error:

```python
normalize_text("محمد و علي")
# -> 'محمد وعلي'
normalize_text("محمد و علي", attach_waw=False)
# -> 'محمد و علي'
normalize_text("انشاء الله")
# -> 'ان شاء الله'
normalize_text("والحمدلله، مافي شي")
# -> 'والحمد لله ما في شي'
```

`MAP_WORDS` (the `map_words` default) maps each joined spelling to the separate
one: the forms of "ان شاء الله" and "ما شاء الله", "الحمد لله", names with "عبد",
and common words with "يا", "ما" and "لي/لك". It only holds joined forms that
aren't also another word. Add or remove one:

```python
from asr_utils.normalization import MAP_WORDS

normalize_text("قاللك", map_words={**MAP_WORDS, "قاللك": "قال لك"})
# -> 'قال لك'
normalize_text("مافي شي", map_words={k: v for k, v in MAP_WORDS.items() if k != "مافي"})
# -> 'مافي شي'
```

## Arabic punctuation, dialect letters and sound labels

```python
normalize_text("مرحبا،كيف")
# -> 'مرحبا كيف'
normalize_text("پيتزا و ڤيديو")
# -> 'بيتزا وفيديو'
```

Only known sound labels are removed. Other bracketed text is speech:

```python
normalize_text("نعم [music] [ قد أفلح المؤمنون ]")
# -> 'نعم قد افلح المؤمنون'
```

## Presets for scoring

Many references write every "ة" as "ه" (all of MASC, our SADA), so use
`SCORING_LETTERS` on both sides when scoring. It isn't the default, because
training text should keep the correct spelling. `LEADERBOARD_LETTERS` has the
letter folds of the Open Universal Arabic ASR Leaderboard, not its other rules:

```python
from asr_utils.normalization import LEADERBOARD_LETTERS, SCORING_LETTERS

normalize_text("منذ البداية", map_letters=SCORING_LETTERS)
# -> 'منذ البدايه'
normalize_text("سؤال عن شيء", map_letters=LEADERBOARD_LETTERS)
# -> 'سوال عن شي'
```

See the `normalize_numbers` docstring for what is still not handled
(fractions outside "ونص"/"وربع" after a multiplier, ordinals).
