from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass(frozen=True)
class Document:
    """Ham veri setinden okunan tekil doküman modeli."""
    doc_id: int
    title: str
    content: str


@dataclass(frozen=True)
class SkipEntry:
    """
    Postings listesi üzerindeki atlama işaretçisi (Skip Pointer).
    Hem açık liste (target_index) hem sıkıştırılmış akış (byte_offset) için uyumludur.
    """
    source_index: int
    target_index: int
    target_doc_id: int
    byte_offset: Optional[int] = None


@dataclass
class QueryMetrics:
    """Deneysel analiz (Latency ve karşılaştırma sayısı) için ölçüm verisi."""
    latency_ms: float
    comparisons: int
    skips_used: int = 0


@dataclass
class QueryResult:
    """Sorgu motorunun arayüze ve benchmark modülüne döndüğü standart çıktı."""
    doc_ids: List[int]
    metrics: QueryMetrics
    parsed_query: str = ""


class BasePreprocessor(ABC):
    """[Kişi A] RegEx tokenization, stop-word temizliği ve TR/EN stemming arayüzü."""

    @abstractmethod
    def tokenize(self, text: str) -> List[str]:
        """Metni RegEx ile ham token listesine ayırır."""
        pass

    @abstractmethod
    def process(self, text: str) -> List[str]:
        """Tokenization, küçük harf, stop-word temizliği ve stemming uygular."""
        pass


class BaseCodec(ABC):
    """[Kişi A] Gap Encoding + Variable Byte (VB) sıkıştırma arayüzü."""

    @abstractmethod
    def encode(self, doc_ids: List[int]) -> bytes:
        """Sıralı DocID listesini fark kodlaması ve VB ile bayt dizisine sıkıştırır."""
        pass

    @abstractmethod
    def decode(self, payload: bytes) -> List[int]:
        """Sıkıştırılmış bayt dizisini orijinal sıralı DocID listesine çözer."""
        pass


class BaseSkipPointerBuilder(ABC):
    """[Kişi B] √P aralıklı Skip Pointer oluşturucu arayüzü."""

    @abstractmethod
    def build(self, postings: List[int]) -> List[SkipEntry]:
        """Verilen sıralı postings listesi için √P adımlı atlama noktalarını üretir."""
        pass


class BaseInvertedIndex(ABC):
    """[Kişi A] Sözlük (Dictionary) ve Postings yönetim kontratı."""

    @abstractmethod
    def add_document(self, doc: Document) -> None:
        """Dokümanı ön işlemeden geçirip ters dizine ekler."""
        pass

    @abstractmethod
    def get_postings(self, term: str) -> List[int]:
        """Verilen (işlenmiş) terimin sıralı DocID listesini döndürür."""
        pass

    @abstractmethod
    def get_document_frequency(self, term: str) -> int:
        """Terimin geçtiği doküman sayısını (DF) döndürür; sorgu sıralaması için kullanılır."""
        pass

    @abstractmethod
    def get_all_doc_ids(self) -> List[int]:
        """Koleksiyondaki tüm sıralı DocID'leri döndürür (NOT sorguları için zorunlu)."""
        pass

    @abstractmethod
    def get_skip_entries(self, term: str) -> List[SkipEntry]:
        """Terime ait önceden hesaplanmış Skip Pointer listesini döndürür."""
        pass

    @abstractmethod
    def save(self, directory_path: str) -> None:
        """Sözlüğü ve VB ile sıkıştırılmış postings verisini diske kaydeder."""
        pass

    @abstractmethod
    def load(self, directory_path: str) -> None:
        """Diskteki sıkıştırılmış indeksi belleğe yükler."""
        pass


class BaseQueryEngine(ABC):
    """[Kişi B] Boole (AND, OR, NOT) sorgu işlemcisi kontratı."""

    @abstractmethod
    def execute(self, raw_query: str, use_skips: bool = True) -> QueryResult:
        """
        Kullanıcı sorgusunu ayrıştırır, çalıştırır ve performans metrikleriyle döndürür.
        use_skips=False parametresi, benchmark karşılaştırması için zorunludur.
        """
        pass