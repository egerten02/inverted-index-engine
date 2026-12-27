import csv
import math
from pathlib import Path
import time
from dataclasses import dataclass
from typing import Dict, List, Tuple

import matplotlib.pyplot as plt
import numpy as np

DOCS_DIR = Path("docs")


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


def plot_comparisons(results: List[BenchmarkResult], output_path: Path) -> None:
    labels = [f"N={r.list_size}" for r in results]
    std_cmp = [r.standard_comparisons for r in results]
    skip_cmp = [r.skip_comparisons for r in results]

    x = np.arange(len(labels))
    width = 0.34

    fig, ax = plt.subplots(figsize=(8, 5.5))
    bars1 = ax.bar(x - width / 2, std_cmp, width, label="Standart Kesişim", color="#d62728", alpha=0.85)
    bars2 = ax.bar(x + width / 2, skip_cmp, width, label="Skip Pointer Kesişim", color="#2ca02c", alpha=0.9)

    ax.set_title("Skip Pointer Karşılaştırma Sayısı Analizi")
    ax.set_ylabel("Karşılaştırma Sayısı")
    ax.set_xlabel("Liste Boyutu (N)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.legend()

    for bar in bars1:
        h = bar.get_height()
        ax.annotate(f"{int(h)}", (bar.get_x() + bar.get_width() / 2, h),
                    ha="center", va="bottom", fontsize=9)
    for bar, r in zip(bars2, results):
        h = bar.get_height()
        ax.annotate(f"{int(h)}\n(-{r.comparison_reduction_pct:.1f}%)",
                    (bar.get_x() + bar.get_width() / 2, h),
                    ha="center", va="bottom", fontsize=9)

    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()


def plot_latency(results: List[BenchmarkResult], output_path: Path) -> None:
    labels = [f"N={r.list_size}" for r in results]
    std_ms = [r.standard_ms for r in results]
    skip_ms = [r.skip_ms for r in results]

    x = np.arange(len(labels))
    width = 0.34

    fig, ax = plt.subplots(figsize=(8, 5.5))
    bars1 = ax.bar(x - width / 2, std_ms, width, label="Standart Kesişim", color="#1f77b4", alpha=0.85)
    bars2 = ax.bar(x + width / 2, skip_ms, width, label="Skip Pointer Kesişim", color="#ff7f0e", alpha=0.9)

    ax.set_title("Skip Pointer Hız (ms) Karşılaştırması")
    ax.set_ylabel("Ortalama Süre (ms)")
    ax.set_xlabel("Liste Boyutu (N)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.legend()

    for bar in bars1:
        h = bar.get_height()
        ax.annotate(f"{h:.4f} ms", (bar.get_x() + bar.get_width() / 2, h),
                    ha="center", va="bottom", fontsize=8.5)
    for bar in bars2:
        h = bar.get_height()
        ax.annotate(f"{h:.4f} ms", (bar.get_x() + bar.get_width() / 2, h),
                    ha="center", va="bottom", fontsize=8.5)

    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()


def save_summary_csv(results: List[BenchmarkResult], output_path: Path) -> None:
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow([
            "list_size",
            "standard_comparisons",
            "skip_comparisons",
            "comparison_reduction_pct",
            "standard_ms",
            "skip_ms",
        ])
        for r in results:
            writer.writerow([
                r.list_size,
                r.standard_comparisons,
                r.skip_comparisons,
                round(r.comparison_reduction_pct, 2),
                round(r.standard_ms, 4),
                round(r.skip_ms, 4),
            ])


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    summary = run_benchmark([100, 1000, 5000])

    print("=== DENEY PAKETİ B ÖZETİ ===")
    print(format_markdown_table(summary))

    plot_comparisons(summary, DOCS_DIR / "skip_pointer_comparisons.png")
    plot_latency(summary, DOCS_DIR / "skip_pointer_latency.png")
    save_summary_csv(summary, DOCS_DIR / "benchmark_b_summary.csv")
    print(f"\nGrafikler ve CSV tablosu '{DOCS_DIR}/' klasörüne kaydedildi.")


if __name__ == "__main__":
    main()