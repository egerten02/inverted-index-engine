from typing import List
import pytest

from src.core.exceptions import CompressionError
from src.core.interfaces import BasePreprocessor, Document
from src.indexing.inverted_index import InvertedIndex

class DummyPreprocessor(BasePreprocessor):
    """Testleri dış bağımlılıktan izole etmek için basit boşluk tabanlı ön işleyici."""

    def tokenize(self, text: str) -> List[str]:
        return text.lower().split()

    def process(self, text: str) -> List[str]:
        return self.tokenize(text)

def test_inverted_index_builds_sorted_unique_postings() -> None:
    index = InvertedIndex(preprocessor=DummyPreprocessor())

    index.add_document(Document(doc_id=1, title="search", content="engine search fast"))
    index.add_document(Document(doc_id=2, title="index", content="inverted index engine"))
    index.add_document(Document(doc_id=3, title="fast", content="fast query engine"))

    # 'search' Doc 1 içinde 2 kez geçse de postings listesinde 1 kez yer almalı
    assert index.get_postings("search") == [1]
    assert index.get_document_frequency("search") == 1
    assert index.get_collection_frequency("search") == 2

    # 'engine' 3 dokümanda da var ve sıralı olmalı
    assert index.get_postings("engine") == [1, 2, 3]
    assert index.get_document_frequency("engine") == 3
    assert index.get_all_doc_ids() == [1, 2, 3]

def test_out_of_order_documents_remain_sorted() -> None:
    index = InvertedIndex(preprocessor=DummyPreprocessor())

    index.add_document(Document(doc_id=10, title="a", content="alpha"))
    index.add_document(Document(doc_id=2, title="b", content="alpha"))
    index.add_document(Document(doc_id=5, title="c", content="alpha"))

    assert index.get_postings("alpha") == [2, 5, 10]
    assert index.get_all_doc_ids() == [2, 5, 10]

def test_unknown_term_and_negative_doc_id() -> None:
    index = InvertedIndex(preprocessor=DummyPreprocessor())

    assert index.get_postings("olmayan_kelime") == []
    assert index.get_document_frequency("olmayan_kelime") == 0
    assert index.get_skip_entries("olmayan_kelime") == []

    with pytest.raises(ValueError):
        index.add_document(Document(doc_id=-1, title="bad", content="doc"))

def test_save_without_codec_raises_compression_error(tmp_path) -> None:
    index = InvertedIndex(preprocessor=DummyPreprocessor())
    with pytest.raises(CompressionError):
        index.save(str(tmp_path))