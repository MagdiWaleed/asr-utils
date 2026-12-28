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
}

# غير واضح, غيرواضح, #غير_واضح, #غير-واضح
UNCLEAR = re.compile(r"غير[\s_\-]*واضح")
_TAG_WORDS = (r"موسيقى|موسيقي|ضحك|صراخ|تصفيق|بكاء|غناء|music|noise|sing\w*|laugh\w*"
              r"|cry\w*|scream\w*|sniff\w*|applause")
# Fixed words only: brackets also hold real speech.
TAG = re.compile(rf"[\[({{<]\s*(?:{_TAG_WORDS})\s*[\])}}>]", re.I)
LABEL_ONLY = re.compile(r"\W*(?:overlap|unclear|inaudible|nan)\W*", re.I)
MAX_LETTERS_PER_SECOND = 25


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
