"""Usage examples for asr-metrics. Run directly: python example.py

See example.md for the same examples with their real output shown inline.
"""

from asr_utils.metrics import BAD_CLIPS, COMBINED_LETTERS, COMBINED_WORDS, calculate_wer, calculate_cer, check_sample, score_wer


def main():
    # Single pair
    print(calculate_wer("the cat sat on the mat", "the cat stood on the mat"))
    print(calculate_cer("cat", "cut"))

    # Batch (pooled): sums edit distance and unit count across every pair
    # before dividing once, this is the correct way to aggregate over a
    # dataset. Averaging each pair's individual WER instead gives a
    # different (wrong, for benchmark purposes) number.
    refs = ["a b", "a b c d"]
    hyps = ["a x", "a b c x"]
    print(calculate_wer(refs, hyps))

    # Multiply by 100 for a percentage, matching how ASR benchmarks report it
    print(calculate_wer("the cat sat", "the dog sat") * 100)

    # words written joined count as errors
    print(calculate_wer("لالالالا", "لا لا لا لا"))

    # score_wer: leaderboard WER, fair WER and what was wrong, in one call.
    # Needs asr-normalization 4.0.0 or later.
    refs = ["منذ البدايه و انشاء الله", "الاولاد غير واضح", "طيب يلا [music]", "نعم"]
    hyps = ["منذ البداية وان شاء الله", "الاولاد هنا", "طيب يلا", "نعم" + " نعم" * 12]
    result = score_wer(refs, hyps, ids=["c1", "c2", "c3", "c4"])
    print(round(result.leaderboard_wer, 3), round(result.fair_wer_all, 3), round(result.fair_wer, 3))
    # combined_wer: every method together, the most lenient score
    lenient = score_wer(["سؤال عن شيء اسويلك"], ["سوال عن شي اسوي لك"])
    print(lenient.fair_wer, lenient.combined_wer)
    print(score_wer(["ماء بارد"], ["ما بارد"]).combined_wer)
    print(result.rows, result.fair_rows, result.dropped, result.cleaned)
    print(result.runaway_count, round(result.runaway_wer_points, 1))
    print(result.exception[0].reason)
    for e in result.exception:
        print(e)
    # nothing wrong: an empty list
    print(score_wer(["نعم اكيد"], ["نعم اكيد"]).exception)
    # your own filter, called with the reference only
    print(score_wer(["نعم اكيد", "تجربة"], ["نعم اكيد", "x"], skip=lambda ref: "test call" if ref == "تجربة" else None).dropped)

    # bad_clips: add a clip to the known broken references, or remove one
    refs = ["نعم اكيد", "تجربة"]
    print(score_wer(refs, refs, ids=["a", "b"], bad_clips={**BAD_CLIPS, "b": "wrong text"}).dropped)
    print(score_wer(refs, refs, ids=["a", "114_1"]).dropped)
    print(score_wer(refs, refs, ids=["a", "114_1"], bad_clips={k: v for k, v in BAD_CLIPS.items() if k != "114_1"}).dropped)

    # combined_words and combined_letters: add or remove one
    print(score_wer(["طيب"], ["طب"]).combined_wer)
    print(score_wer(["طيب"], ["طب"], combined_words={**COMBINED_WORDS, "طب": "طيب"}).combined_wer)
    words = {k: v for k, v in COMBINED_WORDS.items() if k != "كدا"}
    print(score_wer(["كده"], ["كدا"], combined_words=words).combined_wer)
    print(score_wer(["كتاب"], ["كطاب"], combined_letters={**COMBINED_LETTERS, "ط": "ت"}).combined_wer)
    letters = {k: v for k, v in COMBINED_LETTERS.items() if k != "ء"}
    print(score_wer(["ماء"], ["ما"], combined_letters=letters).combined_wer)

    # check_sample: the filter on its own
    print(check_sample("طيب يلا {موسيقى}"))
    print(check_sample("[ضحك]"))
    print(check_sample("احب الموسيقى"))


if __name__ == "__main__":
    main()
