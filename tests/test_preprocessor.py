import pytest

from src.preprocessing.preprocessor import TextPreprocessor

def test_english_tokenization_and_punctuation() -> None:
    prep = TextPreprocessor(language="en", remove_stopwords=False)
    tokens = prep.tokenize("Hello, World! Inverted-Index 2026: fast & clean.")
    assert tokens == ["hello", "world", "inverted", "index", "fast", "clean"]

def test_english_stopwords_and_porter_stemming() -> None:
    prep = TextPreprocessor(language="en", stemmer_type="porter", remove_stopwords=True)
    result = prep.process("The connected systems are running and connections work.")

    # 'the', 'are', 'and' stop-word olarak elenmeli
    assert "the" not in result
    assert "and" not in result
    # 'connected ve 'connections' aynı köke ('connect') indirgenmeli
    assert result.count("connect") == 2
    assert "run" in result

def test_turkish_case_folding_and_stemming() -> None:
    prep = TextPreprocessor(language="tr", stemmer_type="snowball", remove_stopwords=True)

    # Türkçe büyük İ ve I harfleri doğru küçülmeli
    tokens = prep.tokenize("İSTANBUL ve IĞDIR")
    assert tokens == ["istanbul", "ve", "ığdır"]

    # Stop-word ('ve', 'bir') elenmeli; aynı kelimenin farklı çekimleri aynı köke düşmeli
    processed = prep.process("Kitaplar ve kitapların içinde bir bilgi vardır.")
    assert "ve" not in processed
    assert "bir" not in processed
    assert processed[0] == processed[1]

def test_empty_text_returns_empty_list() -> None:
    prep = TextPreprocessor(language="en")
    assert prep.tokenize("") == []
    assert prep.process("   12345 !!!  ") == []

def test_invalid_configurations_raise_value_error() -> None:
    with pytest.raises(ValueError):
        TextPreprocessor(language="de")
    with pytest.raises(ValueError):
        TextPreprocessor(language="tr", stemmer_type="porter")