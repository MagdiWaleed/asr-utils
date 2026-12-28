# Scoring Arabic ASR fairly

What we found by checking the
[Open Universal Arabic ASR Leaderboard](https://github.com/Natural-Language-Processing-Elm/open_universal_arabic_asr_leaderboard)
(December 2026), and where each fix belongs.

**Status:** the `normalize_text` and WER function rows below are done, in
[`asr-normalization`](packages/normalization/README.md) and
[`asr-metrics`](packages/metrics/README.md). Overlap with training data and how models
are run are still up to whoever runs the test.

## Where each fix goes

| Where | What goes there |
|---|---|
| `normalize_text` | Attach a separate `و`; separate joined words like `انشاء الله`; turn `،؛؟` into spaces; convert `پ ڤ ڢ ڨ گ چ` instead of deleting them; remove tags like `[music]` |
| WER function (`score_wer`) | Treat `ة` and `ه` as the same in the fair score; leave broken references out of it and list each one; report runaway outputs: how many clips, and how many WER points they add |
| Test data | Correct the broken references; mark clips that also appear in training data |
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

1. **Report two scores:** `leaderboard_wer` and `fair_wer`. Label them and don't
   mix them. `combined_wer` is the most lenient and hides a few real errors, so never
   report it alone or next to someone else's leaderboard score.
2. **Never drop anything silently.** Broken references are left out of `fair_wer`
   only, chosen from the reference and never from a model's output, and always listed.
   Runaway outputs are model errors: they stay in, with their effect as a separate number.
3. **Rerun the models you compare against** with the same scorer and settings.
4. **Say which test files you used.** The leaderboard's files and the full public
   sets have slightly different rows.

## What works today

```python
from asr_utils.metrics import score_wer

result = score_wer(["منذ البدايه"], ["منذ البداية"])
result.leaderboard_wer
# -> 0.5
result.fair_wer
# -> 0.0
```

`leaderboard_wer` uses the leaderboard's own text rules and matched its `eval.py`
normalizer on all six sets. To submit a score there, still use `eval.py` itself.

## Not known yet

- Whether MASC is missing rows compared with the original IEEE release. We only
  compared it with a Hugging Face copy.
- Whether Common Voice or MGB-2 test clips also appear in their training data.
- What the 142 SADA clips labelled "unclear" really say.
