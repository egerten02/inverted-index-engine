from typing import List

from src.core.exceptions import CompressionError
from src.core.interfaces import BaseCodec

class GapEncoder:
    """
    Sıralı DocID listesini fark dizisine (d-gaps) dönüştürür ve geri çözer.
    Örnek: [10, 15, 18] <-> [10, 5, 3]
    """

    @staticmethod
    def encode(doc_ids: List[int]) -> List[int]:
        """Artan sıradaki DocID listesini gap listesine çevirir."""
        if not doc_ids:
            return []

        if doc_ids[0] < 0:
            raise CompressionError(f"DocID negatif olamaz: {doc_ids[0]}")

        gaps: List[int] = [doc_ids[0]]
        for i in range(1, len(doc_ids)):
            gap = doc_ids[i] - doc_ids[i -1]
            if gap <= 0:
                raise CompressionError(
                    f"Postings listesi kesin artan sırada olmalıdır: "
                    f"{doc_ids[i - 1]} -> {doc_ids[i]}"
                )
            gaps.append(gap)
        return gaps

    @staticmethod
    def decode(gaps: List[int]) -> List[int]:
        """Gap listesini kümülatif toplam ile orijinal DocID listesine çevirir."""
        if not gaps:
            return []

        doc_ids: List[int] = []
        running_total = 0
        for idx, gap in enumerate(gaps):
            if gap < 0 or (idx > 0 and gap == 0):
                raise CompressionError(f"Geçersiz gap değeri: {gap}")
            running_total += gap
            doc_ids.append(running_total)
        return doc_ids

class VariableByteCodec(BaseCodec):
    """
    Gap Encoding + Variable Byte (VB) bayt seviyesinde sıkıştırma sınıfı.
    Her baytta:
      - En soldaki bit (0x80 / 128): 1 ise sayının son baytı, 0 ise devam baytı.
      - Sağdaki 7 bit (0x7F): 128 tabanındaki veri parçası.
    """

    CONTINUATION_BIT = 0x80     # 128 (1000_0000) -> Son bayt işaretçisi
    PAYLOAD_MASK = 0x7F         # 127 (0111_1111) -> Veri bitleri maskesi

    def __init__(self, use_gap_encoding: bool = True) -> None:
        self.use_gap_encoding = use_gap_encoding

    @classmethod
    def _encode_number(cls, number: int) -> List[int]:
        """Tek bir negatif olmayan tam sayısı VB bayt listesine dönüştürür."""
        if number < 0:
            raise CompressionError(f"VB kodlama negatif sayıları desteklemez: {number}")

        encoded_bytes: List[int] = []
        while True:
            # Sayının 128'e bölümünden kalanı (en sağdaki 7 bit) başa ekle
            encoded_bytes.insert(0, number & cls.PAYLOAD_MASK)
            if number < cls.CONTINUATION_BIT:
                break
            number >>= 7 # number = number // 128 ile aynı, bit düzeyinde daha hızlı

        # Sayının bittiğini belirtmek için son baytın en soldaki bitini 1 yap (+128)
        encoded_bytes[-1] |= cls.CONTINUATION_BIT
        return encoded_bytes

    def encode(self, doc_ids: List[int]) -> bytes:
        """Sıralı DocID listesini (isteğe bağlı Gap +) VB ile sıkıştırıp bytes döndürür."""
        if not doc_ids:
            return b""

        numbers = GapEncoder.encode(doc_ids) if self.use_gap_encoding else doc_ids
        byte_stream = bytearray()
        for num in numbers:
            byte_stream.extend(self._encode_number(num))
        return bytes(byte_stream)

    def decode(self, payload: bytes) -> List[int]:
        """VB ile sıkıştırılmış bayt dizisini orijinal sıralı DocID listesine çözer."""
        if not payload:
            return []

        numbers: List[int] = []
        current = 0
        has_unfinished_number = False

        for byte in payload:
            if byte < self.CONTINUATION_BIT:
                # Sol bit 0: sayı devam ediyor, mevcut değeri 7 bit sola kaydır (x128)
                current = (current << 7) | byte
                has_unfinished_number = True
            else:
                # Sol bit 1: sayının son baytı, 128 bayrağını temizleyip sayıyı tamamla
                current = (current << 7) | (byte & self.PAYLOAD_MASK)
                numbers.append(current)
                current = 0
                has_unfinished_number = False

        # Bayt akışı bitiş bayrağı (1) olmadan yarıda kesildiyse veri bozuktur
        if has_unfinished_number:
            raise CompressionError("Bozuk veya yarım kalmış Variable Byte akışı.")

        return GapEncoder.decode(numbers) if self.use_gap_encoding else numbers