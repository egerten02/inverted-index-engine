from typing import Dict, List, Tuple

from src.core.interfaces import SkipEntry


def intersect(postings_a: List[int], postings_b: List[int]) -> Tuple[List[int], int]:
    """
    İki sıralı postings listesinin standart O(x+y) kesişimini hesaplar.

    Returns:
        (kesişim_listesi, karşılaştırma_sayısı)
    """
    result: List[int] = []
    comparisons = 0
    i, j = 0, 0
    len_a, len_b = len(postings_a), len(postings_b)

    while i < len_a and j < len_b:
        comparisons += 1
        doc_a = postings_a[i]
        doc_b = postings_b[j]

        if doc_a == doc_b:
            result.append(doc_a)
            i += 1
            j += 1
        elif doc_a < doc_b:
            i += 1
        else:
            j += 1

    return result, comparisons


def intersect_with_skips_detailed(
    postings_a: List[int],
    postings_b: List[int],
    skips_a: List[SkipEntry],
    skips_b: List[SkipEntry],
) -> Tuple[List[int], int, int]:
    """
    Skip Pointer destekli hızlı INTERSECT algoritması.

    Returns:
        (kesişim_listesi, karşılaştırma_sayısı)
    """
    skip_map_a: Dict[int, SkipEntry] = {s.source_index: s for s in skips_a}
    skip_map_b: Dict[int, SkipEntry] = {s.source_index: s for s in skips_b}

    result: List[int] = []
    comparisons = 0
    skips_used = 0
    i, j = 0, 0
    len_a, len_b = len(postings_a), len(postings_b)

    while i < len_a and j < len_b:
        comparisons += 1
        doc_a = postings_a[i]
        doc_b = postings_b[j]

        if doc_a == doc_b:
            result.append(doc_a)
            i += 1
            j += 1
        elif doc_a < doc_b:
            skip = skip_map_a.get(i)
            if skip is not None and skip.target_doc_id <= doc_b:
                i = skip.target_index
                while True:
                    next_skip = skip_map_a.get(i)
                    if next_skip is not None and next_skip.target_doc_id <= doc_b:
                        i = next_skip.target_index
                        skips_used += 1
                    else:
                        break
            else:
                i += 1
        else:
            skip = skip_map_b.get(j)
            if skip is not None and skip.target_doc_id <= doc_a:
                j = skip.target_index
                skips_used += 1
                while True:
                    next_skip = skip_map_b.get(j)
                    if next_skip is not None and next_skip.target_doc_id <= doc_a:
                        j = next_skip.target_index
                        skips_used += 1
                    else:
                        break
            else:
                j += 1

    return result, comparisons, skips_used

def intersect_with_skips(
    postings_a: List[int],
    postings_b: List[int],
    skips_a: List[SkipEntry],
    skips_b: List[SkipEntry],
) -> Tuple[List[int], int]:
    """
    Mevcut birim testlerle uyumlu Skip Pointer destekli INTERSECT sarmalayıcısı.
    """
    result, comparisons, _ = intersect_with_skips_detailed(
        postings_a, postings_b, skips_a, skips_b
    )
    return result, comparisons