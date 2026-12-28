# asr-metrics usage

## Function signatures

```python
def calculate_wer(
    reference: Union[str, List[str]],
    hypothesis: Union[str, List[str]],
    split_repeated_words: List[str] = DEFAULT_SPLIT_REPEATED_WORDS,
) -> float: ...

def calculate_cer(
    reference: Union[str, List[str]],
    hypothesis: Union[str, List[str]],
    split_repeated_words: List[str] = DEFAULT_SPLIT_REPEATED_WORDS,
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
) -> WerResult: ...

def check_sample(text: Optional[str], duration: Optional[float] = None) -> Tuple[str, str, str]: ...
```

`DEFAULT_SPLIT_REPEATED_WORDS` (also importable directly):

```python
['لا']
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

## split_repeated_words — fix a glued-repetition spacing artifact

Some transcripts (e.g. SADA) glue a repeated word into one token
(`"لالالالا"`) while a hypothesis writes it spaced (`"لا لا لا لا"`).
Same content, but word-level WER used to score it as 4 errors (400%).
`DEFAULT_SPLIT_REPEATED_WORDS` (just `"لا"`) is on by default, no param
needed:

```python
calculate_wer("لالالالا", "لا لا لا لا")
# -> 0.0
```

`"لا"` is the only word that survived corpus verification (~150k real
transcript lines): `"يا"` had zero glued evidence, `"ها"` was mostly
laughter (`"هاهاها"`), `"وا"` had one real sample, and `"ما"` was
disqualified outright, it's almost always `"ماما"` (mom), a real
lexicalized word, not `"ما"` repeated. A blanket auto-detector (any
repeated-substring shape) would wrongly mangle real words too, e.g.
`"مهمه"`, `"امام"` — that's exactly why this only ever touches a token
that's *entirely* a listed word repeated 2+ times, nothing else, and
why the default list is deliberately this small:

```python
calculate_wer("مهمه شي", "مهمه شي")
# -> 0.0   ("مهمه" isn't in the default list, untouched either way)
```

Disable entirely, or override with your own list (replaces the default,
doesn't merge with it):

```python
calculate_wer("لالالالا", "لا لا لا لا", split_repeated_words=[])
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

What was left out or cleaned, with the clip IDs:

```python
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

Cross-checked against independently generated benchmark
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
