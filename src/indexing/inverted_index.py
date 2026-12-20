from bisect import bisect_left
from collections import defaultdict
import json
from pathlib import Path
from typing import Dict, List, Optional

from src.core.exceptions import CompressionError
from src.core.interfaces import (
    BaseCodec,
    BaseInvertedIndex,
    BasePreprocessor,
    BaseSkipPointerBuilder,
    Document,
    SkipEntry,
)

class InvertedIndex(BaseInvertedIndex):
    """
    Bellekte dinamik Dictionary ve sıralı Postings List yapısını yöneten Ters Dizin sınıfı.
    Ayrıca Zipf/Heaps deneyleri için koleksiyon frekansı (CF) ve toplam token istatistiklerini tutar.
    """

    def __init__(
            self,
            preprocessor: BasePreprocessor,
            codec: Optional[BaseCodec] = None,
            skip_builder: Optional[BaseSkipPointerBuilder] = None,
    ) -> None:
        self._preprocessor = preprocessor
        self._codec = codec
        self._skip_builder = skip_builder

        # Dictionary -> Postings List: {"term": [doc_id_1, doc_id_2, ...]}
        self._index: Dict[str, List[int]] = defaultdict(list)

        # Zipf analizi için her terimin koleksiyondaki toplam geçme sayısı (Collection Frequency)
        self._collection_freq: Dict[str, int] = defaultdict(int)

        # Sistemdeki tüm benzersiz ve sıralı DocID'ler (NOT sorguları için zorunlu)
        self._all_doc_ids: List[int] = []
        self._doc_id_set: set[int] = set()
        
        # İsteğe bağlı doküman başlıkları (UI'da sonuç gösterirken kolaylık sağlar)
        self._doc_titles: Dict[int, str] = {}

        # Önceden hesaplanmış Skip Pointer önbelleği (Kişi B'nin modülüyle dolar)
        self._skip_pointers: Dict[str, List[SkipEntry]] = {}

        # Heaps kanunu için işlenen toplam token sayacı
        self.total_tokens: int = 0

    @staticmethod
    def _insert_sorted_unique(sorted_list: List[int], value: int) -> None:
        """
        Bir DocID'yi listeye artan sırayı koruyarak ve tekrar etmeden ekler.
        Dokümanlar genelde sıralı geldiği için son elemana bakmak O(1) hızlı yol sağlar.
        """
        if not sorted_list or sorted_list[-1] < value:
            sorted_list.append(value)
            return
        if sorted_list[-1] == value:
            return

        # Dokümanlar sırasız gelirse ikili arama (binary search) ile doğru konuma yerleştir
        pos = bisect_left(sorted_list, value)
        if pos == len(sorted_list) or sorted_list[pos] != value:
            sorted_list.insert(pos, value)

    def add_document(self, doc: Document) -> None:
        """Dokümanın başlık ve içeriğini ön işleyip ters dizine ekler."""
        if doc.doc_id < 0:
            raise ValueError(f"DocID negatif olamaz: {doc.doc_id}")

        if doc.doc_id not in self._doc_id_set:
            self._doc_id_set.add(doc.doc_id)
            self._insert_sorted_unique(self._all_doc_ids, doc.doc_id)
            self._doc_titles[doc.doc_id] = doc.title

        combined_text = f"{doc.title} {doc.content}".strip()
        tokens = self._preprocessor.process(combined_text)
        if not tokens:
            return

        self.total_tokens += len(tokens)

        # Aynı doküman içinde bir terim birden fazla kez geçebilir:
        # CF her geçişte artar, ancak Postings List'e DocID yalnızca bir kez eklenir.
        seen_in_doc: set[str] = set()
        for token in tokens:
            self._collection_freq[token] += 1
            if token not in seen_in_doc:
                seen_in_doc.add(token)
                self._insert_sorted_unique(self._index[token], doc.doc_id)

    def get_postings(self, term: str) -> List[int]:
        """Verilen (işlenmiş) terimin sıralı DocID listesinin kopyasını döndürür."""
        return list(self._index.get(term, []))

    def get_document_frequency(self, term: str) -> int:
        """Terimin geçtiği benzersiz doküman sayısını (DF) döndürür."""
        return len(self._index.get(term, []))

    def get_collection_frequency(self, term: str) -> int:
        """Terimin tüm koleksiyondaki toplam geçme sayısını (CF) döndürür."""
        return self._collection_freq.get(term, 0)

    def get_vocabulary_size(self) -> int:
        """Sözlükteki benzersiz terim sayısını (M) döndürür."""
        return len(self._index)

    def get_all_doc_ids(self) -> List[int]:
        """Koleksiyondaki tüm sıralı DocID'leri döndürür (NOT sorguları için)."""
        return list(self._all_doc_ids)

    def get_doc_title(self, doc_id: int) -> str:
        """Verilen DocID'nin başlığını döndürür."""
        return self._doc_titles.get(doc_id, "")

    def build_skip_pointers(self) -> None:
        """Atanmış bir SkipPointerBuilder varsa tüm terimler için atlama işaretçilerini üretir."""
        if self._skip_builder is None:
            raise ValueError("Skip Pointer üretmek için bir BaseSkipPointerBuilder verilmelidir.")
        self._skip_pointers = {
            term: self._skip_builder.build(postings)
            for term, postings in self._index.items()
        }

    def get_skip_entries(self, term: str) -> List[SkipEntry]:
        """Terime ait önceden hesaplanmış Skip Pointer listesini döndürür."""
        return list(self._skip_pointers.get(term, []))

    def set_codec(self, codec: BaseCodec) -> None:
        """Sıkıştırma/disk kaydı için kullanılacak codec nesnesini sonradan atar."""
        self._codec = codec

    def save(self, directory_path: str) -> None:
        """
        Sözlük metadata'sını JSON olarak, postings listerini ise
        BaseCodec (Gap + VB) ile sıkıştırılmış tek bir binary dosya (.bin) olarak diske yazar.
        """
        if self._codec is None:
            raise CompressionError("Diske sıkıştırılmış kayıt için bir BaseCodec atanmalıdır.")

        out_dir = Path(directory_path)
        out_dir.mkdir(parents=True, exist_ok=True)

        postings_bin_path = out_dir / "postings.bin"
        dictionary_meta: Dict[str, Dict[str, int]] = {}

        with postings_bin_path.open("wb") as bin_file:
            offset = 0
            for term, postings in self._index.items():
                encoded_bytes = self._codec.encode(postings)
                length = len(encoded_bytes)
                bin_file.write(encoded_bytes)

                dictionary_meta[term] = {
                    "df": len(postings),
                    "cf": self._collection_freq[term],
                    "offset": offset,
                    "length": length,
                }
                offset += length

        meta_payload = {
            "total_tokens": self.total_tokens,
            "all_doc_ids": self._all_doc_ids,
            "doc_titles": {str(k): v for k, v in self._doc_titles.items()},
            "dictionary": dictionary_meta,
        }
        (out_dir / "dictionary.json").write_text(
            json.dumps(meta_payload, ensure_ascii=False),
            encoding="utf-8",
        )

    def load(self, directory_path: str) -> None:
        """Diskteki dictionary.json ve postings.bin dosyalarından indeksi geri yükler."""
        if self._codec is None:
            raise CompressionError("Diskten sıkıştırılmış okuma için bir BaseCodec atanmalıdır.")

        in_dir = Path(directory_path)
        meta_path = in_dir / "dictionary.json"
        postings_bin_path = in_dir / "postings.bin"

        if not meta_path.exists() or not postings_bin_path.exists():
            raise FileNotFoundError(f"İndeks dosyaları bulunamadı: {in_dir}")

        meta_payload = json.loads(meta_path.read_text(encoding="utf-8"))

        self._index.clear()
        self._collection_freq.clear()
        self._skip_pointers.clear()

        self.total_tokens = int(meta_payload["total_tokens"])
        self._all_doc_ids = list(meta_payload["all_doc_ids"])
        self._doc_id_set = set(self._all_doc_ids)
        self._doc_titles = {int(k): v for k, v in meta_payload.get("doc_titles", {}).items()}

        with postings_bin_path.open("rb") as bin_file:
            for term, info in meta_payload["dictionary"].items():
                bin_file.seek(info["offset"])
                raw_bytes = bin_file.read(info["length"])
                self._index[term] = self._codec.decode(raw_bytes)
                self._collection_freq[term] = int(info("cf"))