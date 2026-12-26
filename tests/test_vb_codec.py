from pathlib import Path
from typing import List
import pytest

from src.compression.vb_codec import GapEncoder, VariableByteCodec
from src.core.exceptions import CompressionError
from src.core.interfaces import BasePreprocessor, Document
from src.indexing.inverted_index import InvertedIndex

class DummyPreprocessor(BasePreprocessor):
    def tokenize(self, text: str) -> List[str]:
        return text.lower().split()

    def process(self, text: str) -> List[str]:
        return self.tokenize(text)

def test_gap_encoder_roundtrip_and_validation() -> None:
    original = [10, 15, 18, 100, 1005]
    gaps = GapEncoder.encode(original)
    assert gaps == [10, 5, 3, 82, 905]
    assert GapEncoder.decode(gaps) == original

    # Sırasız veya tekrarlı liste hata fırlatmalı
    with pytest.raises(CompressionError):
        GapEncoder.encode([10, 10, 20])
    with pytest.raises(CompressionError):
        GapEncoder.encode([20, 10])

def test_vb_codec_textbook_example() -> None:
    codec = VariableByteCodec(use_gap_encoding=True)
    doc_ids = [824, 829, 215406]
    encoded = codec.encode(doc_ids)

   # Gap'ler: 824 -> [6, 184], 5 -> [133], 214577 -> [13, 12, 177] (Toplam 6 bayt)
    assert list(encoded) == [6, 184, 133, 13, 12, 177]
    assert len(encoded) == 6
    assert codec.decode(encoded) == doc_ids

def test_vb_codec_edge_cases() -> None:
    codec = VariableByteCodec()

    assert codec.encode([]) == b""
    assert codec.decode(b"") == []
    assert codec.decode(codec.encode([0])) == [0]
    assert codec.decode(codec.encode([1, 2, 3, 4, 5])) == [1, 2, 3, 4, 5]
    assert codec.decode(codec.encode([1, 127, 128, 16383, 16384, 10_000_000])) == [
        1, 127, 128, 16383, 16384, 10_000_000
    ]

    # Son baytında 0x80 bitiş bayrağı olmayan yarım kalmış akış hata vermeli
    with pytest.raises(CompressionError):
        codec.decode(bytes([6]))

def test_inverted_index_save_and_load_with_vb_codec(tmp_path: Path) -> None:
    codec = VariableByteCodec()
    index = InvertedIndex(preprocessor=DummyPreprocessor(), codec=codec)

    for doc_id in range(1, 51):
        index.add_document(
            Document(doc_id=doc_id, title=f"doc {doc_id}", content="common term data")
        )

    save_dir = tmp_path / "compressed_index"
    index.save(str(save_dir))

    # Disk dosyaları oluşmuş olmalı
    assert (save_dir / "dictionary.json").exists()
    assert (save_dir / "postings.bin").exists()

    # Yeni boş bir indeks nesnesine diskten geri yükle ve birebir eşitliği doğrula
    loaded_index = InvertedIndex(preprocessor=DummyPreprocessor(), codec=codec)
    loaded_index.load(str(save_dir))

    assert loaded_index.get_postings("common") == list(range(1, 51))
    assert loaded_index.get_document_frequency("common") == 50
    assert loaded_index.get_all_doc_ids() == list(range(1, 51))
    assert loaded_index.total_tokens == index.total_tokens