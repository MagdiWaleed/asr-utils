# asr-metrics

WER/CER for ASR evaluation. Replaces `jiwer`. Standard Levenshtein
distance, pure stdlib, no dependencies (`score_wer` also needs `asr-normalization`).

With everything `score_wer` needs:

```
pip install "git+https://github.com/MagdiWaleed/asr-utils.git@metrics-v3.0.0#subdirectory=packages/metrics" "git+https://github.com/MagdiWaleed/asr-utils.git@normalization-v5.0.0#subdirectory=packages/normalization"
```

Only `calculate_wer` and `calculate_cer`:

```
pip install "git+https://github.com/MagdiWaleed/asr-utils.git@metrics-v3.0.0#subdirectory=packages/metrics"
```

- **`score_wer`**: give it raw text, get a full report. Use this to compare models.
- **`calculate_wer`, `calculate_cer`**: score the text exactly as you pass it.
- **`check_sample`**: says if a reference is broken, without scoring.

```python
from asr_utils.metrics import calculate_wer, calculate_cer

calculate_wer("the cat sat", "the dog sat")
# -> 0.3333333333333333
calculate_cer("cat", "cut")
# -> 0.3333333333333333
```

`reference`/`hypothesis` are each a single string, or equal-length lists
of strings for batch (pooled) scoring.

## score_wer: a full report from two lists

```python
from asr_utils.metrics import score_wer

references = ["منذ البدايه", "كلام غير واضح", "شكرا لك"]
model_outputs = ["منذ البداية", "كلام", "شكرا لك"]
result = score_wer(references, model_outputs, ids=["a", "b", "c"])

result.leaderboard_wer
# -> 0.42857142857142855
result.fair_wer
# -> 0.0
result.combined_wer
# -> 0.0
result.dropped
# -> {'unclear': ['b']}
result.exception[0].reason
# -> 'unclear'
```

| Field | Meaning |
|---|---|
| `leaderboard_wer` | Every row, with the text rules of the Open Universal Arabic ASR Leaderboard |
| `fair_wer` | Uses `normalize_text` and treats `ة` and `ه` as the same. Broken references are left out |
| `combined_wer` | Every method together, for the lowest WER: `fair_wer`, plus the letters and words below, and spaces ignored (`اسويلك` = `اسوي لك`) |
| `fair_wer_all` | The same rules on every row, so you see what leaving rows out changed |
| `dropped`, `cleaned` | Clip IDs left out of `fair_wer`, or scored with a sound tag removed, by reason |
| `runaway_count`, `runaway_wer_points` | Outputs more than 10 words longer than the reference, and what they add to `leaderboard_wer`. Counted, never dropped |
| `rows`, `fair_rows` | Rows scored in total, and behind `fair_wer` |
| `exception` | Every sample that needs a look, each with a `reason`. Empty when nothing was wrong |

- Pass `durations=` (seconds) to also find references with too much text for their audio.
- Pass `ids=` to also use `BAD_CLIPS`, 61 known broken references in public test sets.
- Pass `skip=` for your own filter. It gets the reference and returns a reason, or `None`.
- The `asr_utils.metrics` logger warns with the counts. It never logs the text.

Needs `asr-normalization` 4.0.0 or later. More in [`example.md`](example.md).

### What combined_wer treats as the same

On by default. Change them with `combined_letters=` and `combined_words=`.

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

`combined_wer` can hide a few real errors, shown as side effects. Use `fair_wer` as the
main score and `combined_wer` to see how much is only spelling. Different words, like
`طب`/`طيب` or `هذه`/`هذي`, are still errors in both.

## Equations

$$
\text{WER} = \frac{\sum_{i=1}^{N} \text{EditDistance}(\text{ref}_i^{words},\ \text{hyp}_i^{words})}{\sum_{i=1}^{N} |\text{ref}_i^{words}|}
$$

$$
\text{CER} = \frac{\sum_{i=1}^{N} \text{EditDistance}(\text{ref}_i^{chars},\ \text{hyp}_i^{chars})}{\sum_{i=1}^{N} |\text{ref}_i^{chars}|}
$$

`EditDistance` is standard Levenshtein distance (substitutions +
insertions + deletions, each cost 1). `N` is the batch size (`N=1` for
a single string pair). Both sums are **pooled across the whole batch
before dividing once**, not the mean of each pair's individual rate,
that's a different (wrong, for corpus-level reporting) number.

Equivalently for `N=1`, the familiar single-utterance form:

$$
\text{WER} = \frac{S + D + I}{N_{\text{ref words}}}, \qquad
\text{CER} = \frac{S + D + I}{N_{\text{ref chars}}}
$$

where `S`/`D`/`I` are substitutions/deletions/insertions from the
optimal alignment.

## Repeated words written joined

`"لالالالا"` against `"لا لا لا لا"` is 4 errors in `calculate_wer` and also counts in
`fair_wer`. `combined_wer` ignores spaces, so there it's no error.

## Usage examples

See [`example.md`](example.md) (with real output shown inline) or run
[`example.py`](example.py) directly.

## Validated against real data

`leaderboard_wer` matches the leaderboard's `eval.py` text rules plus `jiwer` on all 12
runs checked (two models, six test sets).

`calculate_wer` reproduced published `results.json` WER/CER within ~1 point on 3 of 4
real benchmark datasets after normalizing with `asr_utils.normalization`.
See `example.md` for the full table and the one dataset that diverged
(ruled out as an implementation bug, cause external to this package).
