import pytest
from src.query_engine.query_parser import QueryParser


def test_simple_and_or_precedence():
    parser = QueryParser()
    # AND önceliği OR'dan yüksektir: a OR (b AND c)
    assert parser.to_postfix("a OR b AND c") == ["a", "b", "c", "AND", "OR"]


def test_parentheses_override_precedence():
    parser = QueryParser()
    assert parser.to_postfix("(a OR b) AND c") == ["a", "b", "OR", "c", "AND"]


def test_not_operator_precedence():
    parser = QueryParser()
    assert parser.to_postfix("a AND NOT b") == ["a", "b", "NOT", "AND"]


def test_unmatched_parentheses_raises():
    parser = QueryParser()
    with pytest.raises(ValueError):
        parser.to_postfix("(a AND b")
    with pytest.raises(ValueError):
        parser.to_postfix("a AND b)")