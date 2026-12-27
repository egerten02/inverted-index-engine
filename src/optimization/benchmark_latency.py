import math
import time
from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass
class BenchmarkResult:
    list_size: int
    standard_comparisons: int
    skip_comparisons: int
    standard_ms: float
    skip_ms: float

    @property
    def comparison_reduction_pct(self) -> float:
        if self.standard_comparisons == 0:
            return 0.0
        return (
            (self.standard_comparisons - self.skip_comparisons)
            / self.standard_comparisons
        ) * 100.0


def _build_skip_map(postings: List[int]) -> Dict[int, Tuple[int, int]]:
    """sqrt(P) adımlı basit skip haritası: kaynak_indeks -> (hedef_indeks, hedef_doc_id)."""
    length = len(postings)
    step = int(math.isqrt(length))
    if step <= 1 or length < 4:
        return {}

    skip_map: Dict[int, Tuple[int, int]] = {}
    idx = 0
    while idx + step < length:
        target = idx + step
        skip_map[idx] = (target, postings[target])
        idx = target
    return skip_map


def intersect_standard(a: List[int], b: List[int]) -> Tuple[List[int], int]:
    res: List[int] = []
    i = j = comparisons = 0
    while i < len(a) and j < len(b):
        comparisons += 1
        if a[i] == b[j]:
            res.append(a[i])
            i += 1
            j += 1
        elif a[i] < b[j]:
            i += 1
        else:
            j += 1
    return res, comparisons


def intersect_with_skip(a: List[int], b: List[int]) -> Tuple[List[int], int]:
    skip_a = _build_skip_map(a)
    skip_b = _build_skip_map(b)

    res: List[int] = []
    i = j = comparisons = 0
    while i < len(a) and j < len(b):
        comparisons += 1
        if a[i] == b[j]:
            res.append(a[i])
            i += 1
            j += 1
        elif a[i] < b[j]:
            skip = skip_a.get(i)
            if skip is not None and skip[1] <= b[j]:
                i = skip[0]
            else:
                i += 1
        else:
            skip = skip_b.get(j)
            if skip is not None and skip[1] <= a[i]:
                j = skip[0]
            else:
                j += 1
    return res, comparisons


def run_benchmark(sizes: List[int], repeats: int = 5) -> List[BenchmarkResult]:
    results: List[BenchmarkResult] = []
    for size in sizes:
        a = list(range(0, size))
        b = list(range(0, size, max(1, size // 25)))

        std_res, std_cmp = intersect_standard(a, b)
        skip_res, skip_cmp = intersect_with_skip(a, b)
        if std_res != skip_res:
            raise AssertionError(f"Sonuç uyuşmazlığı (size={size})")

        t0 = time.perf_counter()
        for _ in range(repeats):
            intersect_standard(a, b)
        std_ms = ((time.perf_counter() - t0) / repeats) * 1000.0

        t1 = time.perf_counter()
        for _ in range(repeats):
            intersect_with_skip(a, b)
        skip_ms = ((time.perf_counter() - t1) / repeats) * 1000.0

        results.append(
            BenchmarkResult(
                list_size=size,
                standard_comparisons=std_cmp,
                skip_comparisons=skip_cmp,
                standard_ms=std_ms,
                skip_ms=skip_ms,
            )
        )
    return results


def format_markdown_table(results: List[BenchmarkResult]) -> str:
    lines = [
        "| Liste Boyutu | Standart Karşılaştırma | Skip Karşılaştırma | Azalma (%) | Standart (ms) | Skip (ms) |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        lines.append(
            f"| {r.list_size} | {r.standard_comparisons} | {r.skip_comparisons} | "
            f"{r.comparison_reduction_pct:.1f}% | {r.standard_ms:.4f} | {r.skip_ms:.4f} |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    summary = run_benchmark([100, 1000, 5000])
    print(format_markdown_table(summary))