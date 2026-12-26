import math
from typing import List

from src.core.interfaces import BaseSkipPointerBuilder, SkipEntry


class SkipPointerBuilder(BaseSkipPointerBuilder):
    """Sıralı postings listeleri için √P aralıklı Skip Pointer oluşturucu."""

    def build(self, postings: List[int]) -> List[SkipEntry]:
        """
        Verilen sıralı postings listesi için ⌊√P⌋ adımlı atlama noktaları üretir.
        Liste uzunluğu 4'ten küçükse atlama işaretçisi oluşturmanın avantajı olmadığı için boş liste döner.
        """
        length = len(postings)
        if length < 4:
            return []

        step = int(math.isqrt(length))
        if step <= 1:
            return []

        skip_entries: List[SkipEntry] = []
        current_index = 0

        while current_index + step < length:
            target_index = current_index + step
            skip_entries.append(
                SkipEntry(
                    source_index=current_index,
                    target_index=target_index,
                    target_doc_id=postings[target_index],
                )
            )
            current_index = target_index

        return skip_entries     