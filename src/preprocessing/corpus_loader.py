from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator, Optional
import nltk
from nltk.corpus import reuters

from src.core.exceptions import CorpusLoadError
from src.core.interfaces import Document

class BaseCorpusLoader(ABC):
    """Tüm veri seti okuyucuları için ortak soyut temel sınıf (OOP kontratı)."""

    @abstractmethod
    def load(self) -> Iterator[Document]:
        """
        Veri setindeki dokümanları tek tek okur ve Document nesnesi olarak üretir (yield).
        """
        pass

class ReutersLoader(BaseCorpusLoader):
    """
    NLTK üzerinden Reuters-21578 haber koleksiyonunu okuyan sınıf.
    """

    def __init__(self, auto_download: bool = True, limit: Optional[int] = None) -> None:
        """
        :param auto_download: Veri seti bilgisayarda yoksa otomatik indirilsin mi?
        :param limit: Testlerde hızlı çalışmak için okunacak maksimum doküman sayısı (None = hepsi).
        """
        self.auto_download = auto_download
        self.limit = limit

    def _ensure_dataset(self) -> None:
        """Reuters paketinin yerel diskte var olduğundan emin olur."""
        try:
            reuters.fileids()
        except LookupError as exc:
            if not self.auto_download:
                raise CorpusLoadError(
                    "Reuters veri seti bulunamadı. 'nltk.download(\"reuters\") ile indirin."
                ) from exc
            try:
                nltk.download("reuters", quiet=True)
            except Exception as download_exc:
                raise CorpusLoadError(
                    "Reuters veri seti indirilirken ağ veya disk hatası oluştu."
                ) from download_exc

    def load(self) -> Iterator[Document]:
        self._ensure_dataset()

        file_ids = reuters.fileids()
        if self.limit is not None:
            file_ids = file_ids[: self.limit]

        # DocID'ler Gap Encoding uyumluluğu için 1'den başlayarak sıralı atanır
        for doc_id, file_id in enumerate(file_ids, start=1):
            raw_text = reuters.raw(file_id).strip()
            if not raw_text:
                continue

            # Reuters haberlerinde ilk satır genellikle haber başlığıdır
            lines = raw_text.split("\n", maxsplit=1)
            title = lines[0].strip()
            content = lines[1].strip() if len(lines) > 1 else title

            yield Document(doc_id=doc_id, title=title, content=content)

class CranfieldLoader(BaseCorpusLoader):
    """
    Klasik Cranfield formatındaki ('cran.all.1400') tek dosyalık veri setini okuyan sınıf.
    Format işaretçileri: .I (ID), .T (Başlık), .A (Yazar), .B (Kaynak), .W (İçerik)
    """

    def __init__(self, file_path: str | Path) -> None:
        self.file_path = Path(file_path)

    def load(self) -> Iterator[Document]:
        if not self.file_path.exists() or not self.file_path.is_file():
            raise CorpusLoadError(f"Cranfield dosyası bulunamadı: {self.file_path}")

        try:
            raw_text = self.file_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise CorpusLoadError(f"Dosya okunamadı: {self.file_path}") from exc

        if not raw_text.strip():
            raise CorpusLoadError(f"Cranfield dosyası boş: {self.file_path}")

        current_id: Optional[int] = None
        current_section: Optional[str] = None
        title_lines: list[str] = []
        content_lines: list[str] = []

        for line in raw_text.splitlines():
            stripped = line.strip()

            # Yeni bir doküman kaydı başlıyor (.I 1, .I 2 vb.)
            if stripped.startswith(".I"):
                # Önceki birikmiş dokümanı teslim et
                if current_id is not None:
                    yield Document(
                        doc_id=current_id,
                        title=" ".join(title_lines).strip(),
                        content=" ".join(content_lines).strip(),
                    )

                try:
                    current_id = int(stripped.split()[1])
                except (IndexError, ValueError) as exc:
                    raise CorpusLoadError(f"Geçersiz Cranfield ID satırı: '{stripped}'") from exc

                title_lines = []
                content_lines = []
                current_section = None

            elif stripped == ".T":
                current_section = "T"
            elif stripped == ".W":
                current_section = "W"
            elif stripped in {".A", ".B"}:
                # Yazar ve bibliyografya alanlarını arama içeriğine dahil etmiyoruz
                current_section = "IGNORE"
            else:
                if current_section == "T":
                    title_lines.append(stripped)
                elif current_section == "W":
                    content_lines.append(stripped)

        # Dosya sonundaki dokümanı da teslim et
        if current_id is not None:
            yield Document(
                doc_id=current_id,
                title=" ".join(title_lines).strip(),
                content=" ".join(content_lines).strip(),
            )