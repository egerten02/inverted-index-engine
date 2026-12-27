import math
from src.core.interfaces import SkipEntry
from src.query_engine.intersect import intersect, intersect_with_skips


def _build_skips(postings):
    """Testler için √P aralıklı SkipEntry listesi üreten yardımcı fonksiyon."""
    length = len(postings)
    if length < 4:
        return []
    step = int(math.isqrt(length))
    if step <= 1:
        return []
    skips = []
    idx = 0
    while idx + step < length:
        target = idx + step
        skips.append(
            SkipEntry(
                source_index=idx,
                target_index=target,
                target_doc_id=postings[target],
            )
        )
        idx = target
    return skips


def test_standard_intersect_basic():
    a = [1, 2, 4, 8, 16, 32]
    b = [1, 2, 3, 5, 8, 13, 21, 34]
    result, comparisons = intersect(a, b)
    assert result == [1, 2, 8]
    assert comparisons > 0


def test_standard_intersect_empty():
    assert intersect([], [1, 2, 3]) == ([], 0)
    assert intersect([1, 2], []) == ([], 0)


def test_skip_intersect_matches_standard_and_reduces_comparisons():
    a = list(range(0, 1000))
    b = [50, 250, 500, 750, 999]
    skips_a = _build_skips(a)
    skips_b = _build_skips(b)

    std_res, std_cmp = intersect(a, b)
    skip_res, skip_cmp = intersect_with_skips(a, b, skips_a, skips_b)

    assert skip_res == std_res == b
    assert skip_cmp < std_cmp