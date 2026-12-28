# CLAUDE.md

ASR utilities. Each folder in `packages/` is its own installable package with its own
version and tag, all imported as `asr_utils.<name>`. See `README.md` for the layout,
installing and releasing.

## Working here

- When a change is finished and its tests pass, commit it and push it to `main`. Release
  a version or push a tag only when asked (use the `/update` skill).
- **This GitHub repo is public.** Never commit audio, transcriptions, tokens,
  personal details or anything from `temp/` or `.env`; both are gitignored.
- Keep it simple, don't over-engineer.
- There is no `src/asr_utils/__init__.py` in any package. Don't add one, it breaks the
  shared namespace.
- Tests are plain scripts: `python packages/<name>/tests/test_*.py`.
- `example.py` and `example.md` of a package must stay in sync.
- SSH to GitHub fails on the main dev machine. Push through the `gh` login:
  `git -c credential.helper='!gh auth git-credential' push https://github.com/MagdiWaleed/asr-utils.git main`

## Benchmark data (`packages/data`)

`asr_data(...)` downloads from one private Hugging Face dataset repo (`REPO_ID` in
`data.py`), which must stay private. Benchmarks: casablanca, common_voice_ar, masc,
mgb2, internal, telephony, sada. How to upload is in `packages/data/README.md`.

- **Tokens:** `.env` has two `HF_TOKEN` lines. The active one is read-only, the commented
  one can write. Don't swap them: pass the write token to the upload command only.
- **The Hub holds the only golden copy of `internal`**, nothing is kept in `temp/`. To
  change a benchmark, get it with `asr_data(...)`, rebuild its folder
  (`clip<N>/audio.*` and `clip<N>/transcription.txt`) and upload that. Uploading only
  replaces the benchmarks you name.
- A new or updated benchmark needs no package release, the loader reads the list from
  the Hub.
- **internal:** 28 clips, the golden version: transcriptions corrected by hand and approved on 2026-12-20.
  Older copies elsewhere have the old text, never upload those. WER from before that
  date isn't comparable.
- **telephony:** 751 caller turns. Never upload the original call names, they are
  private; clip numbers match the local `mapping.csv` of the `telephony-benchmark`
  project. Each clip has one second of silence added at both
  ends. References were corrected while looking at `nabrah-stt-1.8.4.2` output (157 are
  its own text), which favours that model.
- **sada:** 5,272 approved clips of the SADA 2022 test split, re-annotated by us. Its text is
  already normalized (ة is ه, most numbers are digits). `normalize_text` keeps ة by
  default, so score with `score_wer` from `packages/metrics` (it treats ة and ه as the
  same) or correct output counts as errors.
- To add another annotated export, use the `/add-annotated-dataset` skill.
- Descriptive metadata for internal and telephony is empty on purpose. Never invent
  metadata.
