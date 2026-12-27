---
name: add-annotated-dataset
description: >
  Turn an annotated dataset export from our annotation platform into a
  benchmark in asr_utils.data and push it to the private Hugging Face
  repo. Keeps only approved clips with the text the annotator settled on
  (approved reference, approved model output, or their edit) and leaves
  out ignored, skipped and unfinished ones. Use when the user says "add
  this annotated dataset", "import the annotations", "push the reviewed
  data to huggingface", or points at a folder of clipN/{clip.wav,info.json}.
---

Args: the export folder and a short benchmark name (`sada`, `telephony`).
If the name isn't given, take the obvious one from the dataset and say so.

The export is the platform's "Download ZIP", unzipped:
`clip<N>/{clip.wav,info.json}`. What counts is `record.state`:

| state | text used |
|---|---|
| `approved_ground_truth` | `record.ground_truth` |
| `approved_model_output` | `record.transcription` |
| `approved_modified_transcription` | `record.edited_transcription` |
| `ignored`, `skipped`, `pending`, `in_progress`, anything else | left out |

`edited_transcription` is often filled on other states too. It only counts
for `approved_modified_transcription`.

## Rules

- `info.json` holds annotator names and emails. Never print, commit or
  upload them. `import_annotations.py` drops them.
- Original names go in the metadata only if they are harmless. If they hold
  phone numbers, people's names or anything private, leave them out.
- Never invent metadata. If a source, licence or dialect can't be confirmed,
  leave it out. For private data keep `"metadata": {}`.
- Don't print transcripts of private data. Counts are enough.
- The export is only read. Everything made here stays in `temp/`.

## Steps

1. **Look at the export.** Count the states, and check that folder contents
   are all the same, the audio opens, and clip numbers have no surprises.
   Compare the clip count with the original set if it is known, and tell
   the user how many clips are missing from the export.

2. **Check the text.** Compare the references with the original dataset if
   it can be found. Our platform has held already normalized text before
   (SADA: ة written as ه, number words as digits). `normalize_text` keeps ة
   by default, so this changes WER. If it happens, say it in the benchmark's
   `description` and to the user.

3. **Recover the original properties**, if there is a trustworthy source.
   Make a CSV with a `clip` column, `source_id` for the original name, and
   `subset` for the split the card should chart (dialect, usually). Prove the
   match on every clip (length, text) before using it; if it isn't exact,
   go without.

4. **Import:**
   ```
   python packages/data/scripts/import_annotations.py <export> "temp/data/benchmark-data/<Folder>" [--metadata extra.csv]
   ```
   Clips approved with empty text are left out and listed. Report them,
   don't fill them in.

5. **Register it** in `packages/data/scripts/benchmarks.json` (`folder` and
   `metadata`; a `title` needs all the other fields too). Add the name to
   `packages/data/README.md`, the error line in `packages/data/example.md`,
   and `CLAUDE.md`.

6. **Build without uploading**, then check the sample count, statuses, and
   that no email address is in the zip's `samples.json`:
   ```
   python packages/data/scripts/upload.py <name> --root temp/data/benchmark-data --build-only
   ```

7. **Upload.** Asking for this skill is the go-ahead. If the name already
   exists on the Hub, this replaces it: ask first. The write token is the
   commented `HF_TOKEN` line in `.env`; pass it to this command only and
   never print it:
   ```
   HF_TOKEN="$(sed -n 's/^# *HF_TOKEN=\([^[:space:]]*\).*/\1/p' .env | head -1)" \
     python packages/data/scripts/upload.py <name> --root temp/data/benchmark-data
   ```

8. **Verify.** Download it with the read token into an empty
   `ASR_DATA_CACHE`, and compare every text with `info.json` and every audio
   file with `clip.wav`. Check the repo is still private and the other
   benchmarks are unchanged.

9. **Run `packages/data/tests/test_*.py`, commit, push.**

10. **Report:** kept and left-out counts per state, hours, anything odd in
    the text, and that `approved_model_output` clips favour the model that was
    annotated. Keep the export and the audio + transcription folder in
    `temp/`; delete them only when the user asks.
