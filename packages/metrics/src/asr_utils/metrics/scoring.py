import logging
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Union

from .filtering import BAD_CLIPS, REASONS, check_sample
from .metrics import _edit_distance, _edit_distance_any_spacing
from .spelling import COMBINED_LETTERS, COMBINED_WORDS

logger = logging.getLogger("asr_utils.metrics")

# The rules of the Open Universal Arabic ASR Leaderboard's eval.py (July 2026
# version), written from its behaviour. Punctuation is deleted, not turned into
# a space, because that is what the leaderboard does.
_LEADERBOARD_CHARS = str.maketrans({
    **dict.fromkeys("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~،؛؟", None),
    **{chr(c): None for c in range(0x064B, 0x0653)},
    "پ": "ب", "ڤ": "ف", "آ": "ا", "أ": "ا", "إ": "ا", "ؤ": "و", "ئ": "ي", "ء": None,
    **dict(zip("٠١٢٣٤٥٦٧٨٩", "0123456789")),
})
_LEADERBOARD_WAW = re.compile(r"(^|\s)و\s+")


def _leaderboard_normalize(text: str) -> str:
    return " ".join(_LEADERBOARD_WAW.sub(r"\1و", text.translate(_LEADERBOARD_CHARS)).split())


# Added to normalize_text's own letters. Many references write every ة as ه (all
# of MASC, our SADA), so without this fold correct spelling is an error.
_FAIR_LETTERS = {"ة": "ه"}


def _normalizer(extra_letters: Dict[str, str], extra_words: Dict[str, str]) -> Callable[[str], str]:
    # Imported here, so calculate_wer/calculate_cer keep working without it.
    try:
        from asr_utils.normalization import MAP_LETTERS, MAP_WORDS, normalize_text
    except ImportError as e:
        raise ImportError(
            "score_wer needs asr-normalization 4.0.0 or later: pip install "
            '"git+https://github.com/MagdiWaleed/asr-utils.git@main#subdirectory=packages/normalization"') from e
    letters = {**MAP_LETTERS, **extra_letters}
    words = {**MAP_WORDS, **extra_words}
    return lambda text: normalize_text(text, map_letters=letters, map_words=words)


@dataclass
class SampleException:
    """One sample that was dropped, cleaned, or scored but worth a look."""
    index: int          # position in the lists you passed
    id: Union[str, int]     # the clip ID, or the index if no ids were passed
    action: str         # "dropped" or "cleaned" (fair_wer only), or "kept" (scored as usual)
    reason: str         # short name: "unclear", "tag_only", "runaway", or what your skip returned
    message: str        # the reason in words
    reference: Optional[str] = field(repr=False, default=None)
    hypothesis: Optional[str] = field(repr=False, default=None)

    def __str__(self):
        return f"{self.id} {self.action}: {self.message}"


@dataclass
class WerResult:
    """What score_wer returns. WERs are fractions (0.25 = 25%)."""
    leaderboard_wer: float          # every row, the leaderboard's text rules
    fair_wer: float                 # broken references dropped or cleaned
    combined_wer: float             # the lowest: fair_wer's rows, every spelling fold, spaces ignored
    fair_wer_all: float             # the same text rules on every row, to see what filtering changed
    runaway_count: int
    runaway_wer_points: float       # percentage points these outputs add to leaderboard_wer
    rows: int
    fair_rows: int                  # rows behind fair_wer
    dropped: Dict[str, list]        # reason -> clip IDs left out of fair_wer
    cleaned: Dict[str, list]        # reason -> clip IDs scored with a cleaned reference
    exception: List[SampleException]    # empty when nothing was wrong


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
) -> WerResult:
    """Score two equal-length lists: leaderboard WER, fair WER and runaway outputs.

    leaderboard_wer uses the exact text rules of the Open Universal Arabic ASR
    Leaderboard on every row. fair_wer uses normalize_text and also
    treats ة and ه as the same, so spacing and number style don't count as
    errors, and leaves out samples whose reference is broken (see check_sample).
    combined_wer uses every method to get the lowest WER: fair_wer's text and
    rows, plus combined_letters, combined_words, and spaces ignored completely
    ("مالك" = "ما لك"). It is the most lenient, and can hide a few real errors
    ("ماء" = "ما"). Pass raw text, not normalized text.

    Args:
        reference: ground-truth texts.
        hypothesis: model outputs, in the same order.
        ids: clip IDs, for the report and for bad_clips.
        durations: audio lengths in seconds. Without them, references with too
            much text for their audio aren't found.
        skip: your own filter, called as skip(reference). Return a reason to
            leave the sample out of fair_wer, or None/False to keep it. It never
            sees the output, so every model is scored on the same samples.
        bad_clips: {clip ID: reason} of known broken references, defaults to
            BAD_CLIPS (public test sets). Pass {} to turn it off.
        runaway_words: an output more than this many words longer than its
            reference is a runaway (a model repeating itself). Runaways are
            model errors, so they are reported but never dropped.
        combined_letters: letters combined_wer treats as the same, added to
            normalize_text's MAP_LETTERS. See COMBINED_LETTERS for what each does.
        combined_words: {spelling: word} that combined_wer treats as the same,
            added to normalize_text's MAP_WORDS. See COMBINED_WORDS for what each
            does. Pass {**COMBINED_WORDS, "x": "y"} to add one, {} to turn it off.

    Returns:
        WerResult. `result.exception` is an empty list when nothing was wrong,
        otherwise `result.exception[0].reason` says why, and `print()` of an
        entry shows it in words. The "asr_utils.metrics" logger gets one warning
        with the counts, and each sample at INFO level. Logs never hold the text.
    """
    if isinstance(reference, str) or isinstance(hypothesis, str):
        raise TypeError("score_wer takes two lists of texts, use calculate_wer for a single pair")
    reference, hypothesis = list(reference), list(hypothesis)
    n = len(reference)
    ids = list(range(n)) if ids is None else list(ids)
    durations = [None] * n if durations is None else list(durations)
    for name, values in (("hypothesis", hypothesis), ("ids", ids), ("durations", durations)):
        if len(values) != n:
            raise ValueError(f"reference and {name} must have the same length, got {n} and {len(values)}")
    fair_normalize = _normalizer(_FAIR_LETTERS, {})
    combined_normalize = _normalizer(combined_letters, combined_words)

    exceptions: List[SampleException] = []
    dropped: Dict[str, list] = {}
    cleaned: Dict[str, list] = {}

    def note(i, action, reason, message=None):
        e = SampleException(i, ids[i], action, reason, message or REASONS.get(reason, reason), reference[i], hypothesis[i])
        exceptions.append(e)
        logger.info("%s", e)

    leaderboard, fair_all, fair, combined = [0, 0], [0, 0], [0, 0], [0, 0]      # [errors, reference words]

    def add(total, ref_words, hyp_words, distance=_edit_distance):
        errors = distance(ref_words, hyp_words)
        total[0] += errors
        total[1] += len(ref_words)
        return errors

    fair_rows = runaways = runaway_errors = 0
    seen = set()
    for i in range(n):
        ref = reference[i] if isinstance(reference[i], str) else ""
        hyp = hypothesis[i]
        if not isinstance(hyp, str):
            # Leaving it out would reward a model for failing.
            note(i, "kept", "no_output", f"no model output ({type(hyp).__name__}), scored as empty")
            hyp = ""

        ref_words, hyp_words = _leaderboard_normalize(ref).split(), _leaderboard_normalize(hyp).split()
        errors = add(leaderboard, ref_words, hyp_words)
        extra = len(hyp_words) - len(ref_words)
        if extra > runaway_words:
            runaways += 1
            runaway_errors += errors
            note(i, "kept", "runaway", f"the output is {extra} words longer than the reference")

        action, reason, text = check_sample(ref, durations[i])
        if action != "drop":
            listed = bad_clips.get(ids[i])
            if listed == "duplicate" and ids[i] not in seen:
                listed = None
            # Our SADA set has these clips with the English text, which is right.
            if listed == "english_audio" and re.search(r"[A-Za-z]", ref):
                listed = None
            custom = skip(ref) if skip and not listed else None
            if listed or custom:
                action, reason = "drop", listed or (custom if isinstance(custom, str) else "skipped")
        seen.add(ids[i])

        hyp_words = fair_normalize(hyp).split()
        ref_words = fair_normalize(ref).split()
        errors = add(fair_all, ref_words, hyp_words)
        if action == "drop":
            dropped.setdefault(reason, []).append(ids[i])
            note(i, "dropped", reason)
            continue
        fair_rows += 1
        add(combined, combined_normalize(text).split(), combined_normalize(hyp).split(), _edit_distance_any_spacing)
        if action == "clean":
            cleaned.setdefault(reason, []).append(ids[i])
            note(i, "cleaned", reason)
            add(fair, fair_normalize(text).split(), hyp_words)
        else:
            fair[0] += errors
            fair[1] += len(ref_words)

    if not leaderboard[1] or not fair[1] or not combined[1]:
        raise ValueError(f"no reference words left to score ({n - fair_rows} of {n} samples dropped)")
    if exceptions:
        counts: Dict[str, int] = {}
        for e in exceptions:
            counts[f"{e.action} {e.reason}"] = counts.get(f"{e.action} {e.reason}", 0) + 1
        logger.warning("%d of %d samples need a look: %s", len({e.index for e in exceptions}), n,
                       ", ".join(f"{k} ({v})" for k, v in counts.items()))
    return WerResult(
        leaderboard_wer=leaderboard[0] / leaderboard[1],
        fair_wer=fair[0] / fair[1],
        combined_wer=combined[0] / combined[1],
        fair_wer_all=fair_all[0] / fair_all[1],
        runaway_count=runaways,
        runaway_wer_points=100 * runaway_errors / leaderboard[1],
        rows=n,
        fair_rows=fair_rows,
        dropped=dropped,
        cleaned=cleaned,
        exception=exceptions,
    )
