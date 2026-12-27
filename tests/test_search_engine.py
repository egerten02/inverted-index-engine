import pytest
from src.query_engine.search_engine import SearchEngine


@pytest.fixture
def sample_engine():
    index = {
        "python": [1, 2, 4, 5],
        "search": [2, 3, 4],
        "engine": [2, 4, 6],
        "java": [3, 6],
    }
    return SearchEngine(inverted_index=index, all_doc_ids=[1, 2, 3, 4, 5, 6])


def test_end_to_end_and_query(sample_engine):
    res, cmp_cnt = sample_engine.search("Python AND search")
    assert res == [2, 4]
    assert cmp_cnt > 0


def test_end_to_end_or_and_parentheses(sample_engine):
    res, _ = sample_engine.search("(python OR java) AND engine")
    assert res == [2, 4, 6]


def test_end_to_end_not_query(sample_engine):
    res, _ = sample_engine.search("python AND NOT search")
    assert res == [1, 5]


def test_end_to_end_missing_term(sample_engine):
    res, _ = sample_engine.search("python AND nonexistent")
    assert res == []


def test_end_to_end_empty_query(sample_engine):
    res, cmp_cnt = sample_engine.search("   ")
    assert res == []
    assert cmp_cnt == 0