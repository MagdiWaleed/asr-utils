# asr-metrics usage

## Function signatures

```python
def calculate_wer(
    reference: Union[str, List[str]],
    hypothesis: Union[str, List[str]],
) -> float: ...

def calculate_cer(
    reference: Union[str, List[str]],
    hypothesis: Union[str, List[str]],
) -> float: ...
```

```python
def score_wer(
    reference: List[str],
    hypothesis: List[str],
    ids: Optional[Sequence[str]] = None,
    durations: Optional[Sequence[float]] = None,
    skip: Optional[Callable[[str], Union[str, bool, None]]] = None,
    bad_clips: Dict[str, str] = BAD_CLIPS,
    runaway_words: int = 10,
    combined_letters: Dict[str, str] = COMBINED_LETTERS,
    combined_words: Dict[str, str] = COMBINED_WORDS,
) -> WerResult: ...

def check_sample(text: Optional[str], duration: Optional[float] = None) -> Tuple[str, str, str]: ...
```

`calculate_wer` and `calculate_cer` return a fraction (`0.0+`, can exceed `1.0` with many insertions).
Multiply by 100 for a percentage. `reference`/`hypothesis` can each be a
single string, or equal-length lists of strings for batch scoring.

## Single pair

```python
from asr_utils.metrics import calculate_wer, calculate_cer

calculate_wer("the cat sat on the mat", "the cat stood on the mat")
# -> 0.16666666666666666
calculate_cer("cat", "cut")
# -> 0.3333333333333333
```

## Batch — pooled, not averaged

Batch mode sums edit distance and unit count across every pair before
dividing once. This is a different (and correct, for benchmark purposes)
number than averaging each pair's individual WER:

```python
refs = ["a b", "a b c d"]
hyps = ["a x", "a b c x"]
calculate_wer(refs, hyps)
# -> 0.3333333333333333   # pooled: (1+1) / (2+4)
```

Averaging instead would give `(0.5 + 0.25) / 2 = 0.375`, a different
(wrong, for a corpus-level metric) number.

## As a percentage

```python
calculate_wer("the cat sat", "the dog sat") * 100
# -> 33.33333333333333
```

## Words written joined

They count as errors, like any other mismatch. `combined_wer` below ignores spaces:

```python
calculate_wer("لالالالا", "لا لا لا لا")
# -> 4.0
```

## score_wer — two lists in, a full report out

Pass raw text. Needs `asr-normalization` 4.0.0 or later.

```python
from asr_utils.metrics import score_wer

refs = ["منذ البدايه و انشاء الله", "الاولاد غير واضح", "طيب يلا [music]", "نعم"]
hyps = ["منذ البداية وان شاء الله", "الاولاد هنا", "طيب يلا", "نعم" + " نعم" * 12]
result = score_wer(refs, hyps, ids=["c1", "c2", "c3", "c4"])
```

```python
round(result.leaderboard_wer, 3), round(result.fair_wer_all, 3), round(result.fair_wer, 3)
# -> (1.636, 1.273, 1.5)
```

- `leaderboard_wer`: every row, with the exact text rules of the Open Universal
  Arabic ASR Leaderboard.
- `fair_wer`: `ة` = `ه`, spacing and number style ignored, broken references left out.
- `fair_wer_all`: the same rules on every row, so you can see what filtering changed.

- `combined_wer`: every method together, for the lowest WER. The same rows as
  `fair_wer`, plus more letters and words treated as the same, and spaces ignored
  completely. See [combined_wer](#combined_wer--the-letters-and-words-it-treats-as-the-same).

```python
result = score_wer(["سؤال عن شيء اسويلك"], ["سوال عن شي اسوي لك"])
result.fair_wer, result.combined_wer
# -> (1.0, 0.0)
```

It can hide a few real errors, because some different words become equal:

```python
score_wer(["ماء بارد"], ["ما بارد"]).combined_wer
# -> 0.0
```

What was left out or cleaned, with the clip IDs:

```python
result = score_wer(refs, hyps, ids=["c1", "c2", "c3", "c4"])
result.rows, result.fair_rows
# -> (4, 3)
result.dropped
# -> {'unclear': ['c2']}
result.cleaned
# -> {'tag_removed': ['c3']}
```

Runaway outputs are model errors, so they are counted but never dropped:

```python
result.runaway_count
# -> 1
round(result.runaway_wer_points, 1)
# -> 109.1
```

`result.exception` lists every sample that needs a look, with the reason. It's an
empty list when nothing was wrong:

```python
result.exception[0].reason
# -> 'unclear'
str(result.exception[0])
# -> 'c2 dropped: the reference says "unclear" where speech wasn\'t transcribed'
[e.reason for e in result.exception]
# -> ['unclear', 'tag_removed', 'runaway']
score_wer(["نعم اكيد"], ["نعم اكيد"]).exception
# -> []
```

Your own filter gets the reference only, so every model is scored on the same rows:

```python
score_wer(["نعم اكيد", "تجربة"], ["نعم اكيد", "x"], skip=lambda ref: "test call" if ref == "تجربة" else None).dropped
# -> {'test call': [1]}
```

`bad_clips` maps the ID of a known broken reference to its reason. `BAD_CLIPS`, the
default, has 61 clips from the public test sets. Add or remove one:

```python
from asr_utils.metrics import BAD_CLIPS

refs = ["نعم اكيد", "تجربة"]
score_wer(refs, refs, ids=["a", "b"], bad_clips={**BAD_CLIPS, "b": "wrong text"}).dropped
# -> {'wrong text': ['b']}
score_wer(refs, refs, ids=["a", "114_1"]).dropped
# -> {'formal_version': ['114_1']}
score_wer(refs, refs, ids=["a", "114_1"], bad_clips={k: v for k, v in BAD_CLIPS.items() if k != "114_1"}).dropped
# -> {}
```

The `asr_utils.metrics` logger gives one warning with the counts, and each sample at
INFO level (`logging.basicConfig(level=logging.INFO)`). It never logs the text.

Pass `ids` and `durations` (seconds) when you have them: some broken references in the
public test sets can only be found by clip ID or by their length.

## combined_wer — the letters and words it treats as the same

On by default, on top of `normalize_text`'s own `MAP_LETTERS` and `MAP_WORDS`
(`انشاء الله`, `مافي`, `الحمدلله`...):

| Letters (`COMBINED_LETTERS`) | What it does | Side effect |
|---|---|---|
| `ة` → `ه` | Many references write every `ة` as `ه`: `البداية` = `البدايه` | |
| `ى` → `ي` | The final letter is often swapped: `إلى` = `إلي` | `على` = `علي` |
| `ؤ` → `و` | Hamza left out: `سؤال` = `سوال` | |
| `ئ` → `ي` | Hamza left out: `دقائق` = `دقايق` | |
| `ء` removed | Hamza left out: `شيء` = `شي` | `ماء` = `ما` |

| Words (`COMBINED_WORDS`) | What it does |
|---|---|
| `الي` → `اللي` | "Which" written with one `ل`. Side effect: `إلى` = `اللي` |
| `انتي` `انته` `انتا` → `انت` | The last short vowel written as a letter |
| `انو` → `انه`, `لانو` → `لانه`, `عندو` → `عنده` | The "his/it" ending written as it sounds |
| `انتو` → `انتوا`, `كانو` → `كانوا`, `قالو`, `شوفو`, `تنسو` | The silent `ا` left out |
| `هاذا` `هادا` `هاظا` → `هذا`, `هاذي` → `هذي`, `دا` → `ده`, `كدا` → `كده`, `هاداك`, `هادشي` | "This", "that" and "like this" spelled as they sound |
| `ايوا` → `ايوه`, `بكرا` → `بكره`, `برضو` → `برضه`, `هسا`, `برا`, `لسا`, `يما`, `يبا`, `يوبا` | The final `ه` written as `ا` or `و` |
| `رح` → `راح`, `معاك` → `معك`, `معاه`, `معاي`, `معايا`, `ليا`, `ويش`, `لاكن`, `يللا`, `يلاه`, `داود`, `الفلم`, `تليفزيون` | A long vowel written or left out |
| `علشان` → `عشان`, `اتفضل` → `تفضل` | Longer and shorter form of the same word |
| `كتير` → `كثير`, `اكتر`, `تاني`, `تانيه`, `ازا` → `اذا`, `دحين`, `ظابط` → `ضابط`, `بالزبط` → `بالضبط` | `ث`, `ذ` and `ض` written as they sound |
| `اميركا` → `امريكا`, and `اميركي`, `اميركيه` | Two spellings of America |

Different words with a similar meaning, like `طب`/`طيب` or `هذه`/`هذي`, are still
errors. Add or remove a word or a letter:

```python
from asr_utils.metrics import COMBINED_LETTERS, COMBINED_WORDS

score_wer(["طيب"], ["طب"]).combined_wer
# -> 1.0
score_wer(["طيب"], ["طب"], combined_words={**COMBINED_WORDS, "طب": "طيب"}).combined_wer
# -> 0.0
score_wer(["كده"], ["كدا"], combined_words={k: v for k, v in COMBINED_WORDS.items() if k != "كدا"}).combined_wer
# -> 1.0
score_wer(["كتاب"], ["كطاب"], combined_letters={**COMBINED_LETTERS, "ط": "ت"}).combined_wer
# -> 0.0
score_wer(["ماء"], ["ما"], combined_letters={k: v for k, v in COMBINED_LETTERS.items() if k != "ء"}).combined_wer
# -> 1.0
```

## check_sample — the filter on its own

```python
from asr_utils.metrics import check_sample

check_sample("طيب يلا {موسيقى}")
# -> ('clean', 'tag_removed', 'طيب يلا')
check_sample("[ضحك]")
# -> ('drop', 'tag_only', '[ضحك]')
check_sample("احب الموسيقى")
# -> ('keep', '', 'احب الموسيقى')
```

It only looks at the reference. Real speech in brackets, laughter, dialect and mixed
English are kept.

## Validated against real data

Measured with version 1.0.0, which split "لا" by default. Cross-checked against independently generated benchmark
`results.json` numbers by normalizing (`asr_utils.normalization`,
default settings) and pooling every reference/hypothesis pair per
dataset:

| dataset | samples | my WER | published WER | diff |
|---|---|---|---|---|
| common_voice | 10,508 | 11.518 | 11.330 | +0.19 |
| mgb-2 | 5,365 | 13.389 | 13.291 | +0.10 |
| casablanca | 6,818 | 60.312 | 59.653 | +0.66 |

Agreement within ~1 point on 3 of 4 datasets checked (the 4th, masc,
diverged by ~9 points; investigated and ruled out an implementation bug —
verified via hand-worked cases, the standard Levenshtein DP, and a
difflib cross-check on 2000 real samples — the cause is external to this
package, likely a stale `results.json` or a different reference source
upstream).
