"""Filter and score_wer. Needs asr-normalization 4.0.0 or later."""
import logging
import random

from asr_utils.metrics import (
    BAD_CLIPS, COMBINED_LETTERS, COMBINED_WORDS, REASONS, calculate_wer, check_sample, score_wer,
)
from asr_utils.metrics.metrics import _edit_distance, _edit_distance_any_spacing


def _raises(error, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except error:
        return True
    return False


def test_check_sample_drops_broken_references():
    for text in ("الاولاد غيرواضح", "كلام غير واضح هنا", "#غير_واضح", "#غير-واضح"):
        assert check_sample(text)[:2] == ("drop", "unclear"), text
    for text in ("[موسيقى]", "[ضحك]", "(music)", "<noise>", "[Laughs] [صراخ]"):
        assert check_sample(text)[:2] == ("drop", "tag_only"), text
    for text in ("overlap", "nan", "[unclear]", "Inaudible."):
        assert check_sample(text)[:2] == ("drop", "label_only"), text
    for text in ("", "   ", "؟!", None, float("nan")):
        assert check_sample(text)[:2] == ("drop", "empty"), text
    assert check_sample("كلمة طويلة " * 10, 0.5)[:2] == ("drop", "impossible_speed")


def test_check_sample_cleans_tags():
    assert check_sample("طيب يلا {موسيقى}") == ("clean", "tag_removed", "طيب يلا")
    assert check_sample("محلاش نفسش.[music]") == ("clean", "tag_removed", "محلاش نفسش.")


def test_check_sample_keeps_hard_but_real_speech():
    for text in ("(موطني، موطني)", "احب الموسيقى و الغناء", "موسيقى", "هاهاها", "all for africa", "لا", "لا لا لا لا",
                 "الصورة واضحة", "[ قد أفلح المؤمنون ]", "ديزاين singing with us"):
        assert check_sample(text) == ("keep", "", text), text
    assert check_sample("كلمة طويلة " * 10, 10.0)[0] == "keep"
    assert check_sample("كلمة طويلة " * 10)[0] == "keep"        # no duration, no speed check


def test_bad_clips_have_known_reasons():
    assert set(BAD_CLIPS.values()) <= set(REASONS)
    assert len(BAD_CLIPS) == 61


def test_nothing_wrong_means_no_exception():
    r = score_wer(["مرحبا بك", "كيف الحال"], ["مرحبا بك", "كيف حالك"])
    assert r.exception == [] and r.dropped == {} and r.cleaned == {}
    assert r.leaderboard_wer == r.fair_wer == r.fair_wer_all == 1 / 4
    assert r.rows == r.fair_rows == 2


def test_fair_wer_ignores_spelling_and_spacing():
    r = score_wer(["منذ البدايه و انشاء الله خمسة"], ["منذ البداية وان شاء الله 5"])
    assert r.fair_wer == 0.0
    assert r.leaderboard_wer > 0.5


def test_leaderboard_rules():
    # punctuation is deleted (joining words), ؤ ئ ء fold, a separate و is attached
    assert score_wer(["مرحبا،كيف سؤال شيء و هو"], ["مرحباكيف سوال شي وهو"]).leaderboard_wer == 0.0
    # no ة fold, and words written joined count as errors, in both scores
    assert score_wer(["البداية"], ["البدايه"]).leaderboard_wer == 1.0
    assert score_wer(["لالا"], ["لا لا"]).leaderboard_wer == 2.0
    assert score_wer(["لالا"], ["لا لا"]).fair_wer == 2.0


def test_combined_wer_uses_every_method():
    for ref, hyp in [
        ("انشاء الله", "ان شاء الله"), ("محمد و علي", "محمد وعلي"), ("البداية", "البدايه"), ("خمسة", "5"),
        ("شيء", "شي"), ("سؤال", "سوال"), ("على", "علي"), ("اسويلك", "اسوي لك"), ("لالالا", "لا لا لا"),
        ("مصطفى 17", "مصطفى17"),
    ]:
        assert score_wer([ref], [hyp]).combined_wer == score_wer([hyp], [ref]).combined_wer == 0.0, ref
    # fair_wer doesn't change
    assert score_wer(["شيء"], ["شي"]).fair_wer == 1.0
    assert score_wer(["اسويلك"], ["اسوي لك"]).fair_wer == 2.0


def test_every_combined_word_and_letter_works():
    for spelling, word in COMBINED_WORDS.items():
        for prefix in ("", "و"):
            assert score_wer([prefix + word], [prefix + spelling]).combined_wer == 0.0, spelling
        assert word not in COMBINED_WORDS, word         # no chains
    for letter, target in COMBINED_LETTERS.items():
        assert score_wer(["كت" + letter], ["كت" + target]).combined_wer == 0.0, letter
    # fair_wer doesn't use them
    assert score_wer(["كده"], ["كدا"]).fair_wer == 1.0


def test_combined_words_can_be_changed():
    def wer(ref, hyp, **kwargs):
        return score_wer([ref], [hyp], **kwargs).combined_wer

    assert wer("طيب", "طب") == 1.0                      # different words stay different
    assert wer("طيب", "طب", combined_words={**COMBINED_WORDS, "طب": "طيب"}) == 0.0
    assert wer("كده", "كدا", combined_words={}) == 1.0
    assert wer("انشاء الله", "ان شاء الله", combined_words={}) == 0.0     # normalize_text's own stay
    assert wer("ماء", "ما", combined_letters={k: v for k, v in COMBINED_LETTERS.items() if k != "ء"}) == 1.0


def test_combined_wer_still_counts_real_errors():
    assert score_wer(["ذهب محمد الى البيت"], ["ذهب احمد الى البيت"]).combined_wer == 1 / 4
    assert score_wer(["نعم اكيد"], ["نعم"]).combined_wer == 1 / 2
    assert score_wer(["نعم اكيد"], ["نعم اكيد جدا"]).combined_wer == 1 / 2
    assert score_wer(["نعم اكيد"], [None]).combined_wer == 1.0
    # runaways stay in, broken references stay out
    assert score_wer(["نعم اكيد"], ["نعم اكيد" + " اكيد" * 20]).combined_wer == 10.0
    assert score_wer(["نعم اكيد", "كلام غير واضح"], ["نعم اكيد", "x"]).combined_wer == 0.0


def test_any_spacing_distance_against_brute_force():
    def brute(a, b):
        d = [[i + j if not i or not j else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
        for i in range(1, len(a) + 1):
            for j in range(1, len(b) + 1):
                d[i][j] = 1 + min(d[i - 1][j - 1], d[i - 1][j], d[i][j - 1])
                for k in range(i):
                    for m in range(j):
                        if "".join(a[k:i]) == "".join(b[m:j]):
                            d[i][j] = min(d[i][j], d[k][m])
        return d[-1][-1]

    rng = random.Random(0)
    for _ in range(2000):
        a, b = (["".join(rng.choices("اب", k=rng.randint(1, 3))) for _ in range(rng.randint(0, 6))] for _ in "12")
        assert _edit_distance_any_spacing(a, b) == brute(a, b) <= _edit_distance(a, b), (a, b)


def test_dropped_only_from_fair_wer():
    refs = ["نعم اكيد", "كلام غير واضح", "طيب يلا [music]"]
    hyps = ["نعم اكيد", "كلام اخر تماما", "طيب يلا"]
    r = score_wer(refs, hyps, ids=["a", "b", "c"])
    assert r.fair_wer == 0.0 and r.fair_wer_all > 0
    assert r.leaderboard_wer == 3 / 8           # every row, tag word included
    assert r.dropped == {"unclear": ["b"]} and r.cleaned == {"tag_removed": ["c"]}
    assert (r.rows, r.fair_rows) == (3, 2)
    first = r.exception[0]
    assert (first.index, first.id, first.action, first.reason) == (1, "b", "dropped", "unclear")
    assert str(first).startswith("b dropped: ") and first.reference == refs[1]


def test_model_output_never_decides_the_rows():
    refs = ["نعم اكيد", "كلام غير واضح", "شكرا لك"]
    good, bad = score_wer(refs, ["نعم اكيد", "", "شكرا لك"]), score_wer(refs, ["غير واضح", "[music]", "x " * 50])
    assert good.dropped == bad.dropped and good.fair_rows == bad.fair_rows


def test_runaways_are_reported_and_still_scored():
    refs, hyps = ["نعم اكيد", "شكرا لك"], ["نعم اكيد" + " اكيد" * 20, "شكرا لك"]
    r = score_wer(refs, hyps)
    assert r.runaway_count == 1 and r.fair_rows == 2 and r.dropped == {}
    assert r.runaway_wer_points == 100 * 20 / 4 and r.leaderboard_wer == r.fair_wer == 20 / 4
    assert (r.exception[0].reason, r.exception[0].action) == ("runaway", "kept")
    assert score_wer(refs, hyps, runaway_words=20).runaway_count == 0      # more than, not equal


def test_bad_clip_list():
    refs = ["نعم اكيد", "كلام فصيح", "مرة", "مرة"]
    ids = ["x", "114_1", "N08RYJvOPqU_112.461", "N08RYJvOPqU_112.461"]
    r = score_wer(refs, refs, ids=ids)
    assert r.dropped == {"formal_version": ["114_1"], "duplicate": ["N08RYJvOPqU_112.461"]}
    assert r.fair_rows == 2                     # the first of the duplicates stays
    assert score_wer(refs, refs, ids=ids, bad_clips={}).dropped == {}
    # the same SADA clip is fine once its reference is the English that was said
    clip = next(k for k, v in BAD_CLIPS.items() if v == "english_audio")
    assert score_wer(["نعم", "واتش دي"], ["نعم", "x"], ids=["a", clip]).dropped == {"english_audio": [clip]}
    assert score_wer(["نعم", "what do"], ["نعم", "x"], ids=["a", clip]).dropped == {}


def test_skip_filter():
    refs = ["نعم اكيد", "سر", "شكرا"]
    r = score_wer(refs, refs, skip=lambda ref: "private" if ref == "سر" else None)
    assert r.dropped == {"private": [1]} and r.exception[0].reason == "private"
    assert score_wer(refs, refs, skip=lambda ref: ref == "سر").dropped == {"skipped": [1]}


def test_missing_output_counts_as_errors():
    r = score_wer(["نعم اكيد", "شكرا لك"], ["نعم اكيد", None])
    assert r.fair_wer == r.leaderboard_wer == 0.5
    assert (r.exception[0].reason, r.exception[0].action) == ("no_output", "kept")


def test_bad_arguments():
    assert _raises(TypeError, score_wer, "a", "a")
    assert _raises(ValueError, score_wer, ["a"], ["a", "b"])
    assert _raises(ValueError, score_wer, ["a"], ["a"], ids=[])
    assert _raises(ValueError, score_wer, ["a"], ["a"], durations=[1, 2])
    assert _raises(ValueError, score_wer, [], [])
    assert _raises(ValueError, score_wer, ["[music]"], ["a"])


def test_logging_has_reasons_but_no_text():
    records = []
    handler = logging.Handler()
    handler.emit = lambda record: records.append((record.levelname, record.getMessage()))
    log = logging.getLogger("asr_utils.metrics")
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    try:
        score_wer(["نعم اكيد", "سري غير واضح"], ["نعم اكيد", "سري"], ids=["a", "b"])
        assert [level for level, _ in records] == ["INFO", "WARNING"]
        assert records[0][1].startswith("b dropped") and "dropped unclear (1)" in records[1][1]
        assert not any("سري" in message for _, message in records)
        records.clear()
        score_wer(["نعم"], ["نعم"])
        assert records == []
    finally:
        log.removeHandler(handler)
        log.setLevel(logging.NOTSET)


def test_calculate_wer_is_unchanged():
    assert calculate_wer("البداية", "البدايه") == 1.0
    assert calculate_wer(["[music] نعم"], ["نعم"]) == 0.5


if __name__ == "__main__":
    logging.getLogger("asr_utils.metrics").addHandler(logging.NullHandler())
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("ok")
