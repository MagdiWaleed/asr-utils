"""Usage examples for asr-metrics. Run directly: python example.py

See example.md for the same examples with their real output shown inline.
"""

from asr_utils.metrics import BAD_CLIPS, calculate_wer, calculate_cer, check_sample, score_wer, DEFAULT_SPLIT_REPEATED_WORDS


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

    # split_repeated_words: fix a glued-repetition spacing convention
    # (e.g. some SADA transcripts write "لالالالا" instead of
    # "لا لا لا لا") from blowing up WER/CER on identical content.
    # DEFAULT_SPLIT_REPEATED_WORDS (just "لا", corpus-verified) is on by
    # default, no param needed:
    print(DEFAULT_SPLIT_REPEATED_WORDS)
    print(calculate_wer("لالالالا", "لا لا لا لا"))
    # disable entirely, or override with your own list (replaces the
    # default, doesn't merge with it)
    print(calculate_wer("لالالالا", "لا لا لا لا", split_repeated_words=[]))
    print(calculate_wer("مهمه شي", "مهمه شي"))  # untouched, "مهمه" isn't in the default list

    # score_wer: leaderboard WER, fair WER and what was wrong, in one call.
    # Needs asr-normalization 4.0.0 or later.
    refs = ["منذ البدايه و انشاء الله", "الاولاد غير واضح", "طيب يلا [music]", "نعم"]
    hyps = ["منذ البداية وان شاء الله", "الاولاد هنا", "طيب يلا", "نعم" + " نعم" * 12]
    result = score_wer(refs, hyps, ids=["c1", "c2", "c3", "c4"])
    print(round(result.leaderboard_wer, 3), round(result.fair_wer_all, 3), round(result.fair_wer, 3))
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

    # check_sample: the filter on its own
    print(check_sample("طيب يلا {موسيقى}"))
    print(check_sample("[ضحك]"))
    print(check_sample("احب الموسيقى"))


if __name__ == "__main__":
    main()
