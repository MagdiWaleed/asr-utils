from typing import List, Union


def _edit_distance(a: list, b: list) -> int:
    """Levenshtein distance between two sequences (substitution/insertion/
    deletion each cost 1). Equals the standard S+D+I error count used by
    WER/CER."""
    n, m = len(a), len(b)
    if n < m:
        a, b, n, m = b, a, m, n
    previous = list(range(m + 1))
    for i in range(1, n + 1):
        current = [i] + [0] * m
        ai = a[i - 1]
        for j in range(1, m + 1):
            if ai == b[j - 1]:
                current[j] = previous[j - 1]
            else:
                current[j] = 1 + min(previous[j - 1], previous[j], current[j - 1])
        previous = current
    return previous[m]


def _edit_distance_any_spacing(a: List[str], b: List[str]) -> int:
    """Word edit distance where only the letters matter, not where the spaces are:
    "مالك" matches "ما لك" at no cost. Never higher than _edit_distance."""
    if a == b:
        return 0
    rows = [list(range(len(b) + 1))]
    for i in range(1, len(a) + 1):
        previous, current = rows[-1], [i]
        for j in range(1, len(b) + 1):
            x, y = a[i - 1], b[j - 1]
            best = 1 + min(previous[j - 1], previous[j], current[j - 1])
            # Walk back, joining words on the shorter side, until both match.
            k, m = i - 1, j - 1
            while x != y:
                if len(x) < len(y) and k and y.endswith(x):
                    k -= 1
                    x = a[k] + x
                elif len(x) > len(y) and m and x.endswith(y):
                    m -= 1
                    y = b[m] + y
                else:
                    break
            else:
                best = min(best, rows[k][m])
            current.append(best)
        rows.append(current)
    return rows[-1][-1]


def _as_list(x):
    return x if isinstance(x, list) else [x]


def _pooled_rate(reference, hypothesis, tokenize, unit_name: str) -> float:
    refs = _as_list(reference)
    hyps = _as_list(hypothesis)
    if len(refs) != len(hyps):
        raise ValueError(f"reference and hypothesis must have the same length, got {len(refs)} and {len(hyps)}")
    total_distance = 0
    total_units = 0
    for ref, hyp in zip(refs, hyps):
        ref_units = tokenize(ref)
        total_distance += _edit_distance(ref_units, tokenize(hyp))
        total_units += len(ref_units)
    if total_units == 0:
        raise ValueError(f"reference must contain at least one {unit_name}")
    return total_distance / total_units


def calculate_wer(
    reference: Union[str, List[str]],
    hypothesis: Union[str, List[str]],
) -> float:
    """Word Error Rate: (substitutions + deletions + insertions) / reference word count.

    reference/hypothesis: a single string pair, or equal-length lists of
    strings for batch scoring. Batch mode pools edit distance and word
    count across every pair before dividing once (a "corpus-level" WER),
    not the average of each pair's individual WER, those are different
    numbers and the pooled one is what ASR benchmarks report.

    Args:
        reference: ground-truth text, or list of ground-truth texts.
        hypothesis: predicted text, or list of predicted texts (same
            length as reference if both are lists).

    Returns:
        Error rate as a fraction (0.0+, can exceed 1.0 with many
        insertions). Multiply by 100 for a percentage.
    """
    return _pooled_rate(reference, hypothesis, str.split, "word")


def calculate_cer(
    reference: Union[str, List[str]],
    hypothesis: Union[str, List[str]],
) -> float:
    """Character Error Rate: (substitutions + deletions + insertions) / reference character count.

    Same batch/pooling as calculate_wer, see its docstring. Operates on the
    raw character sequence, whitespace counts as a character like any other.

    Args:
        reference: ground-truth text, or list of ground-truth texts.
        hypothesis: predicted text, or list of predicted texts (same
            length as reference if both are lists).

    Returns:
        Error rate as a fraction (0.0+, can exceed 1.0 with many
        insertions). Multiply by 100 for a percentage.
    """
    return _pooled_rate(reference, hypothesis, list, "character")
