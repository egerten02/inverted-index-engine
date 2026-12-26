from src.optimization.skip_pointer_builder import SkipPointerBuilder


def test_short_list_returns_no_skips():
    builder = SkipPointerBuilder()
    assert builder.build([]) == []
    assert builder.build([1, 2, 3]) == []


def test_skip_interval_is_sqrt_p():
    builder = SkipPointerBuilder()
    # P = 16 => step = 4 -> 0->4, 4->8, 8->12
    postings = [i * 10 for i in range(16)]
    skips = builder.build(postings)

    assert len(skips) == 3
    assert skips[0].source_index == 0
    assert skips[0].target_index == 4
    assert skips[0].target_doc_id == 40
    assert skips[1].source_index == 4
    assert skips[1].target_index == 8
    assert skips[2].source_index == 8
    assert skips[2].target_index == 12


def test_non_perfect_square_list():
    builder = SkipPointerBuilder()
    # P = 10 => floor(sqrt(10)) = 3 -> 0->3, 3->6, 6->9
    postings = list(range(10))
    skips = builder.build(postings)

    assert [(s.source_index, s.target_index, s.target_doc_id) for s in skips] == [
        (0, 3, 3),
        (3, 6, 6),
        (6, 9, 9),
    ]