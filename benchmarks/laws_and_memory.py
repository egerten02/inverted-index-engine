import csv
from pathlib import Path
import sys
import time
from typing import List, Tuple

import matplotlib.pyplot as plt
import numpy as np

from src.compression.vb_codec import VariableByteCodec
from src.indexing.inverted_index import InvertedIndex
from src.preprocessing.corpus_loader import ReutersLoader
from src.preprocessing.preprocessor import TextPreprocessor

DOCS_DIR = Path("docs")
INDEX_OUT_DIR = Path("data/reuters_compressed_index")

def bytes_to_mb(num_bytes: int) -> float:
    return num_bytes / (1024 * 1024)

def run_indexing_and_collect_heaps(
        index: InvertedIndex,
        loader: ReutersLoader,
        sample_every: int = 50,
) -> Tuple[List[int], List[int], int, float]:
    """
    Koleksiyonu indekslerken Heaps Kanunu için belirli aralıklarla (T, M) örnekleri toplar.
    """
    t_values: List[int] = []
    m_values: List[int] = []
    doc_count = 0

    start = time.perf_counter()
    for doc in loader.load():
        index.add_document(doc)
        doc_count += 1

        if doc_count % sample_every == 0 or doc_count == 1:
            t_values.append(index.total_tokens)
            m_values.append(index.get_vocabulary_size())

    # Son noktayı mutlaka ekle
    if not t_values or t_values[-1] != index.total_tokens:
        t_values.append(index.total_tokens)
        m_values.append(index.get_vocabulary_size())

    elapsed = time.perf_counter() - start
    return t_values, m_values, doc_count, elapsed

def plot_zipf(index: InvertedIndex, output_path: Path) -> dict:
    """
    Zipf Kanunu (f * r ≈ C) log-log grafiğini çizer ve istatistikleri döndürür.
    """
    freqs = sorted(index._collection_freq.values(), reverse=True)
    ranks = np.arange(1, len(freqs) + 1, dtype=float)
    freqs_arr = np.array(freqs, dtype=float)

    # Log-log doğrusal regresyon: log10(f) = a * log10(r) + log10(C)
    log_r = np.log10(ranks)
    log_f = np.log10(freqs_arr)
    slope, intercept = np.polyfit(log_r, log_f, 1)

    predicted_log_f = slope * log_r + intercept
    ss_res = np.sum((log_f - predicted_log_f) ** 2)
    ss_tot = np.sum((log_f - np.mean(log_f)) ** 2)
    r_squared = 1.0 - (ss_res / ss_tot)

    # İdeal Zipf eğrisi: f = C / r (C = en sık kelimenin frekansı)
    ideal_c = freqs_arr[0]
    ideal_zipf = ideal_c / ranks

    plt.figure(figsize=(8, 5.5))
    plt.loglog(ranks, freqs_arr, label="Gözlemlenen Veri (Reuters)", color="#1f77b4", linewidth=2)
    plt.loglog(
        ranks,
        ideal_zipf,
        "--",
        label=f"İdeal Zipf (f = {int(ideal_c)} / r)",
        color="#d62728",
        linewidth=1.5,
    )
    plt.title(f"Zipf Kanunu Doğrulaması (Eğim = {slope:.3f}, R² = {r_squared:.4f})")
    plt.xlabel("Kelime Sırası - Rank (r) [Log Ölçek]")
    plt.ylabel("Koleksiyon Frekansı (f) [Log Ölçek]")
    plt.grid(True, which="both", linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()

    return {
        "zipf_slope": round(float(slope), 4),
        "zipf_r2": round(float(r_squared), 4),
        "zipf_top_freq_C": int(ideal_c),
    }

def plot_heaps(t_values: List[int], m_values: List[int], output_path: Path) -> dict:
    """
    Heaps Kanunu (M = k * T^b) grafiğini çizer ve k, b parametrelerini hesaplar.
    """
    t_arr = np.array(t_values, dtype=float)
    m_arr = np.array(m_values, dtype=float)

    # Log-log regresyon: log(M) = b * log(T) + log(k)
    log_t = np.log(t_arr)
    log_m = np.log(m_arr)
    b_est, log_k_est = np.polyfit(log_t, log_m, 1)
    k_est = float(np.exp(log_k_est))

    fitted_m = k_est * (t_arr ** b_est)
    ss_res = np.sum((m_arr - fitted_m) ** 2)
    ss_tot = np.sum((m_arr - np.mean(m_arr)) ** 2)
    r_squared = 1.0 - (ss_res / ss_tot)

    plt.figure(figsize=(8, 5.5))
    plt.plot(t_arr, m_arr, label="Gözlemlenen Sözlük Büyümesi (M)", color="#2ca02c", linewidth=2.2)
    plt.plot(
        t_arr,
        fitted_m,
        "--",
        label=f"Heaps Modeli: M = {k_est:.2f} · T^{b_est:.3f} (R² = {r_squared:.4f})",
        color="#ff7f0e",
        linewidth=1.8,
    )
    plt.title("Heaps Kanunu: Koleksiyon Boyutu vs. Sözlük Büyümesi")
    plt.xlabel("Toplam İşlenen Token Sayısı (T)")
    plt.ylabel("Benzersiz Terim / Sözlük Boyutu (M)")
    plt.grid(True, linestyle=":", alpha=0.6)
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()

    return {
        "heaps_k": round(k_est, 4),
        "heaps_b": round(float(b_est), 4),
        "heaps_r2": round(float(r_squared), 4),
    }

def measure_and_plot_compression(
        index: InvertedIndex,
        codec: VariableByteCodec,
        output_path: Path,
) -> dict:
    """
    Sıkıştırma öncesi ve sonrası Disk ile RAM boyutlarını ölçer ve karşılaştırma grafiğini çizer.
    """
    total_postings_entries = 0
    ram_uncompressed_bytes = 0
    ram_compressed_bytes = 0

    for postings in index._index.values():
        total_postings_entries += len(postings)
        # Python list + içindeki her int nesnesinin RAM tüketimi
        ram_uncompressed_bytes += sys.getsizeof(postings) + sum(sys.getsizeof(x) for x in postings)
        encoded = codec.encode(postings)
        ram_compressed_bytes += sys.getsizeof(encoded)

    # Standart 32-bit (4 bayt) sıkıştırmasız binary disk boyutu vs. gerçek postings.bin boyutu
    disk_uncompressed_32bit_bytes = total_postings_entries * 4
    index.save(str(INDEX_OUT_DIR))
    disk_compressed_vb_bytes = (INDEX_OUT_DIR / "postings.bin").stat().st_size

    disk_saving_pct = (1 - disk_compressed_vb_bytes / disk_uncompressed_32bit_bytes) * 100
    ram_saving_pct = (1 - ram_compressed_bytes / ram_uncompressed_bytes) * 100

    # Karşılaştırmalı çubuk grafik
    categories = ["Disk (32-bit vs. VB)", "RAM (List[int] vs. VB bytes)"]
    uncompressed_mb= [
        bytes_to_mb(disk_uncompressed_32bit_bytes),
        bytes_to_mb(ram_uncompressed_bytes),
    ]
    compressed_mb = [
        bytes_to_mb(disk_compressed_vb_bytes),
        bytes_to_mb(ram_compressed_bytes),
    ]

    x = np.arange(len(categories))
    width = 0.34

    fig, ax = plt.subplots(figsize=(8, 5.5))
    bars1 = ax.bar(x - width / 2, uncompressed_mb, width, label="Sıkıştırma Öncesi", color="#d62728", alpha=0.85)
    bars2 = ax.bar(x + width / 2, compressed_mb, width, label="Gap + Variable Byte Sonrası", color="#2ca02c", alpha=0.9)

    ax.set_title("Postings Listesi Bellek ve Disk Sıkıştırma Kazancı (MB)")
    ax.set_ylabel("Boyut (MB)")
    ax.set_xticks(x)
    ax.set_xticklabels(categories)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.legend()

    for bar in bars1:
        h = bar.get_height()
        ax.annotate(f"{h:.2f} MB", (bar.get_x() + bar.get_width() / 2, h),
                    ha="center", va="bottom", fontsize=9)
    for bar in bars2:
        h = bar.get_height()
        ax.annotate(f"{h:.2f} MB", (bar.get_x() + bar.get_width() / 2, h),
                    ha="center", va="bottom", fontsize=9)

    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()

    return {
        "total_postings_entries": total_postings_entries,
        "disk_uncompressed_32_bit_mb": round(bytes_to_mb(disk_uncompressed_32bit_bytes), 4),
        "disk_compressed_vb_mb": round(bytes_to_mb(disk_compressed_vb_bytes), 4),
        "disk_saving_percent": round(disk_saving_pct, 2),
        "ram_uncompressed_mb": round(bytes_to_mb(ram_uncompressed_bytes), 4),
        "ram_compressed_mb": round(bytes_to_mb(ram_compressed_bytes), 4),
        "ram_saving_percent": round(ram_saving_pct, 2),
    }

def save_summary_csv(metrics: dict, output_path: Path) -> None:
    with output_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(["Metrik", "Değer"])
        for key, value in metrics.items():
            writer.writerow([key, value])

def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    print("1/4 Reuters-21578 veri seti yükleniyor ve indeksleniyor...")
    loader = ReutersLoader(auto_download=True)
    preprocessor = TextPreprocessor(language="en", stemmer_type="snowball", remove_stopwords=True)
    codec = VariableByteCodec(use_gap_encoding=True)
    index = InvertedIndex(preprocessor=preprocessor, codec=codec)

    t_values, m_values, doc_count, elapsed = run_indexing_and_collect_heaps(index, loader)
    print(f"    -> {doc_count} doküman, {index.total_tokens:,} token, "
          f"{index.get_vocabulary_size():,} benzersiz terim ({elapsed:.2f} sn)")

    print("2/4 Zipf Kanunu grafiği oluşturuluyor...")
    zipf_stats = plot_zipf(index, DOCS_DIR / "zipf_law.png")

    print("3/4 Heaps Kanunu grafiği oluşturuluyor...")
    heaps_stats = plot_heaps(t_values, m_values, DOCS_DIR / "heaps_law.png")

    print("4/4 Sıkıştırma öncesi/sonrası RAM ve Disk kazancı ölçülüyor...")
    comp_stats = measure_and_plot_compression(index, codec, DOCS_DIR / "compression_comparison.png")

    summary = {
        "dataset": "Reuters-21578",
        "documents": doc_count,
        "total_tokens_T": index.total_tokens,
        "vocabulary_size_M": index.get_vocabulary_size(),
        "indexing_time_sec": round(elapsed, 2),
        **zipf_stats,
        **heaps_stats,
        **comp_stats,
    }
    save_summary_csv(summary, DOCS_DIR / "benchmark_a_summary.csv")

    print("\n=== DENEY PAKETİ A ÖZETİ ===")
    for k, v in summary.items():
        print(f"  {k}: {v}")
    print(f"\nGrafikler ve CSV tablosu '{DOCS_DIR}/' klasörüne kaydedildi.")

if __name__ == "__main__":
    main()