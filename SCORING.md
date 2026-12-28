# Scoring Arabic ASR fairly

What we found by checking the
[Open Universal Arabic ASR Leaderboard](https://github.com/Natural-Language-Processing-Elm/open_universal_arabic_asr_leaderboard)
(December 2026), and where each fix belongs.

**Status:** nothing in the first table is finished yet. The work is tracked in
[#3](https://github.com/MagdiWaleed/asr-utils/issues/3) (normalization) and
[#4](https://github.com/MagdiWaleed/asr-utils/issues/4) (WER).

## Where each fix goes

| Where | What goes there |
|---|---|
| `normalize_text` | `ة` → `ه` as a scoring option; attach a separate `و`; turn `،؛؟` into spaces; convert `پ ڤ ڢ ڨ گ چ` instead of deleting them; remove tags like `[music]` |
| WER function | Report runaway outputs: how many clips, and how many WER points they add |
| Test data | Remove clips labelled "unclear", tag-only clips and broken references; mark clips that also appear in training data |
| How models are run | A high enough output limit, and the same settings for every model |

## Problems, by effect on the score

| # | Problem | Size | Checked |
|---|---|---|---|
| 1 | MASC references always write `ه` for `ة`, so correct spelling is an error | 9-10 WER points on MASC, 3.4-3.9 on the six-set average | Measured on two models |
| 2 | Runaway outputs: a model repeats words endlessly on a few clips | Up to 8.65 points on SADA, from under 1% of clips | Measured on two models |
| 3 | Scores from before and after the July 2026 `eval.py` change are ranked together | About 1.45 points on the average | Size measured on two models; which rows are old comes from the leaderboard's history |
| 4 | The Whisper script stops at 128 tokens, and about 247 SADA references are longer | At most about 3.6 points on SADA | Limit is in the code; effect is an estimate |
| 5 | Some test clips also appear in training data (below) | Helps only models trained on that data | Partly, see below |
| 6 | Bad references: 142 SADA rows contain the label `غير واضح` ("unclear") as if it were speech | About 0.2 points on SADA | Rows counted; effect is an estimate |
| 7 | 92 Casablanca and 4 SADA rows are missing from the leaderboard's files | Very small | Compared with public copies |

Problems 1 and 2 were measured on
[published outputs](https://huggingface.co/abedbanna/Sygma-ASR-Arabic) of Cohere
Arabic 07-2026 and Audar V1 Turbo. They cover 6,087 of the 6,189 SADA clips and
all clips in the other sets. A runaway output is one more than 10 words longer
than its reference.

## Test clips that overlap with training data

- **SADA:** about 166 test clips from 9 recordings seem to be in the training
  split too. This is an estimate from matching text. Audio was compared for only
  8 pairs, and 6 clearly matched.
- **MASC:** video `HQsHUmBHpEo` is in both train and noisy test (62 test clips).
  Clean `lyDNN3x3g0g` and noisy `0XrUCPfGDJQ` look like re-uploads of training
  videos `42kooOTblN4` and `SBH34W8K23k`, judged by text only.
- **Casablanca:** 1,296 of 6,726 test clips (19%) are cut from the same longer
  clip as a validation clip.

If you trained on SADA or MASC, remove the overlapping training clips and
retrain, or leave those test clips out of the score.

## Rules

1. **Report two scores:** one with the leaderboard's exact rules, and one with
   `ة` → `ه` on both sides. Label them and don't mix them.
2. **Never drop bad clips or runaway outputs inside the WER function.** Show
   their effect as a separate number.
3. **Rerun the models you compare against** with the same scorer and settings.
4. **Say which test files you used.** The leaderboard's files and the full public
   sets have slightly different rows.

## What works today

Fair score, using the existing `map_letters` option:

```python
from asr_utils.metrics import calculate_wer
from asr_utils.normalization import normalize_text
from asr_utils.normalization.normalization import MAP_LETTERS

FAIR = {**MAP_LETTERS, "ة": "ه"}

def fair_wer(references, hypotheses):
    refs = [normalize_text(t, map_letters=FAIR) for t in references]
    hyps = [normalize_text(t, map_letters=FAIR) for t in hypotheses]
    return calculate_wer(refs, hyps)

fair_wer(["منذ البدايه"], ["منذ البداية"])
# -> 0.0   (0.5 without the fold)
```

For a score to compare with the leaderboard, use its own `eval.py`.

## Not known yet

- Whether MASC is missing rows compared with the original IEEE release. We only
  compared it with a Hugging Face copy.
- Whether Common Voice or MGB-2 test clips also appear in their training data.
- What the unclear SADA clips really say. Nobody has listened to them.
