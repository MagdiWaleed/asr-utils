"""Find test samples whose reference is broken, so no model could be scored fairly on them.

Only the reference and the audio length are looked at, never a model's output,
so every model is scored on exactly the same samples.
"""
import re
from typing import Optional, Tuple

# reason -> what it means, for logs and SampleException.message
REASONS = {
    "empty": "the reference has no words",
    "label_only": "the reference is only a label, like \"overlap\"",
    "unclear": "the reference says \"unclear\" where speech wasn't transcribed",
    "tag_only": "the reference is only a sound tag, like \"[music]\"",
    "impossible_speed": "the reference has too much text for the length of the audio",
    "tag_removed": "a sound tag was removed from the reference",
    "formal_version": "the reference gives a formal version instead of what was said",
    "written_twice": "the reference has the same words twice, in Arabic and Latin letters",
    "not_arabic": "the reference is a full sentence in another language",
    "english_audio": "the speech is English, the reference spells its sounds in Arabic letters",
    "duplicate": "the same clip is listed twice, the first one is kept",
}

# غير واضح, غيرواضح, #غير_واضح, #غير-واضح
UNCLEAR = re.compile(r"غير[\s_\-]*واضح")
_TAG_WORDS = (r"موسيقى|موسيقي|ضحك|صراخ|تصفيق|بكاء|غناء|music|noise|sing\w*|laugh\w*"
              r"|cry\w*|scream\w*|sniff\w*|applause")
# Fixed words only: brackets also hold real speech.
TAG = re.compile(rf"[\[({{<]\s*(?:{_TAG_WORDS})\s*[\])}}>]", re.I)
LABEL_ONLY = re.compile(r"\W*(?:overlap|unclear|inaudible|nan)\W*", re.I)
MAX_LETTERS_PER_SECOND = 25

# SADA recording 6k_v_SBA_41_1: segments our annotators listened to and rewrote in English.
_SADA_ENGLISH = """
    4_780-8_340 34_710-37_330 45_570-53_590 57_560-62_360 86_090-89_040 93_850-98_130
    109_550-112_230 115_310-121_280 154_370-156_040 158_270-159_770 161_290-162_110
    166_720-169_160 175_580-178_240 201_120-203_690 212_400-214_480 220_270-223_000
    239_910-241_530 247_020-248_200 255_620-257_870 259_960-260_460 273_970-276_970
    279_470-280_520 283_530-285_990 288_170-291_210 291_850-293_230 294_470-297_940
    298_690-305_470 319_800-323_270 325_770-326_710 327_760-331_750 343_320-345_650
    349_840-352_820 354_390-363_320 401_580-404_740 416_680-418_370 429_160-432_960
    434_630-435_210 437_430-441_530 442_800-447_190 452_950-456_290 462_910-467_950
    470_460-472_630 475_520-477_070 479_130-480_700 483_110-489_670 517_260-521_720
    529_210-538_650 544_390-565_160 572_770-575_250 584_410-589_570 592_450-595_280
    605_720-609_650
""".split()

# Broken references no safe pattern finds, by clip ID in the public test sets.
BAD_CLIPS = {
    # Casablanca
    **dict.fromkeys(["114_1", "722_1"], "formal_version"),
    **dict.fromkeys(["49328_1", "11514_1", "12289_1", "13391_2", "13461_3"], "written_twice"),
    # Common Voice
    "common_voice_ar_24113593": "not_arabic",
    # SADA
    **{f"6k_v_SBA_41_1-seg_{segment}": "english_audio" for segment in _SADA_ENGLISH},
    # MASC noisy
    "N08RYJvOPqU_112.461": "duplicate",
}


def check_sample(text: Optional[str], duration: Optional[float] = None) -> Tuple[str, str, str]:
    """Check one reference. Returns (action, reason, text).

    action is "keep", "clean" (score it with the returned text, a sound tag was
    removed) or "drop". reason is a key of REASONS, or "" for "keep".
    duration is the audio length in seconds; without it, speed isn't checked.
    """
    if not isinstance(text, str) or not re.search(r"\w", text):
        return "drop", "empty", text if isinstance(text, str) else ""
    if LABEL_ONLY.fullmatch(text):
        return "drop", "label_only", text
    if UNCLEAR.search(text):
        return "drop", "unclear", text
    cleaned = TAG.sub(" ", text)
    if not re.search(r"\w", cleaned):
        return "drop", "tag_only", text
    letters = len(re.findall(r"[^\W\d_]", cleaned))
    if duration and letters / duration > MAX_LETTERS_PER_SECOND:
        return "drop", "impossible_speed", text
    if cleaned != text:
        return "clean", "tag_removed", " ".join(cleaned.split())
    return "keep", "", text
