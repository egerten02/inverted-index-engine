# Inverted Index Engine

**Gap + Variable Byte sıkıştırma**, **⌊√P⌋ aralıklı Skip Pointer optimizasyonu**, **Shunting-Yard Boole sorgu motoru** ve **Streamlit canlı arama arayüzü** içeren modüler Python arama motoru.

## Özellikler

- **Veri Seti Okuyucular (`CorpusLoader`):** Reuters-21578 (10.788 belge, otomatik NLTK yükleme) ve Cranfield (1.400 belge, yerel dosya).
- **Metin Ön İşleme (`TextPreprocessor`):** RegEx tokenization, TR/EN stop-word temizliği ve Snowball stemming.
- **Ters Dizin & Sıkıştırma (`InvertedIndex` + `VariableByteCodec`):** Sıralı/tekrarsız postings, Gap Encoding + Variable Byte kodlama ve binary disk kalıcılığı (`postings.bin`, `dictionary.json`).
- **Skip Pointer Optimizasyonu (`SkipPointerBuilder`):** Liste uzunluğu P için ⌊√P⌋ aralıklı atlama işaretçileri ile hızlandırılmış `INTERSECT`.
- **Boole Sorgu Motoru (`QueryParser` + `SearchEngine`):** `AND`, `OR`, `NOT` ve parantez desteği (Shunting-Yard → Postfix/RPN), Skip Pointer açık/kapalı metrik kıyası (`latency_ms`, `comparisons`, `skips_used`).
- **Canlı Demo Arayüzü (`Streamlit UI`):** Veri seti geçişi, canlı Skip Pointer karşılaştırması ve sayfalanmış sonuç önizleme.

## Proje Mimarisi

```text
inverted-index-engine/
├── src/
│   ├── core/            # Ortak arayüzler (interfaces.py) ve istisnalar (exceptions.py)
│   ├── preprocessing/   # CorpusLoader (Reuters/Cranfield) ve TextPreprocessor (TR/EN)
│   ├── indexing/        # InvertedIndex (Dictionary & Postings yönetimi)
│   ├── compression/     # Gap Encoding + Variable Byte Codec
│   ├── optimization/    # √P aralıklı SkipPointerBuilder ve benchmark_latency.py
│   ├── query_engine/    # QueryParser (Shunting-Yard), Intersect ve SearchEngine
│   └── ui/              # Streamlit canlı arama arayüzü (app.py)
├── benchmarks/          # Deney Paketi A (laws_and_memory.py)
├── tests/               # Pytest birim ve entegrasyon testleri
├── docs/                # Deney grafikleri (PNG) ve özet tablolar (CSV)
├── data/                # Yerel veri setleri ve sıkıştırılmış indeks (.gitignore)
└── requirements.txt
```

## Kurulum

```bash
git clone [https://github.com/egerten02/inverted-index-engine.git](https://github.com/egerten02/inverted-index-engine.git)
cd inverted-index-engine
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Cranfield Veri Seti (İsteğe Bağlı)

Reuters-21578 ilk çalıştırmada otomatik indirilir. Cranfield için:

```bash
mkdir -p data
curl -L [https://ir.dcs.gla.ac.uk/resources/test_collections/cran/cran.tar.gz](https://ir.dcs.gla.ac.uk/resources/test_collections/cran/cran.tar.gz) -o data/cran.tar.gz
tar -xzf data/cran.tar.gz -C data/
rm data/cran.tar.gz
```

## Kullanım

### Canlı Arama Arayüzü

```bash
PYTHONPATH=. streamlit run src/ui/app.py
```

Örnek sorgular: `oil AND market`, `bank AND (dollar OR yen)`, `export AND NOT japan`

### Testler

```bash
pytest -v
```

### Benchmark Scriptleri

```bash
# Deney Paketi A (Zipf, Heaps, RAM/Disk Sıkıştırma)
PYTHONPATH=. python benchmarks/laws_and_memory.py

# Deney Paketi B (Skip Pointer Latency & Karşılaştırma)
PYTHONPATH=. python src/optimization/benchmark_latency.py
```

## Deneysel Bulgular (Reuters-21578)

### Deney Paketi A — Dil Yasaları ve Sıkıştırma

| Metrik | Sonuç | Not |
| :--- | :--- | :--- |
| **Zipf Yasası Uyumu** | R² = 0,9762 | Stop-word temizliği ve stemming sonrası yüksek güç yasası korelasyonu |
| **Heaps Yasası Uyumu** | k ≈ 14,85, b ≈ 0,5845, R² = 0,9983 | Teorik aralıkla (0,4 ≤ b ≤ 0,6) uyumlu sözlük büyümesi |
| **Disk Sıkıştırma Kazancı** | **%70,33** | Ham `int32` postings vs. Gap + Variable Byte binary çıktı |
| **RAM Sıkıştırma Kazancı** | **%93,58** | Gap + VB sıkıştırmasına ek olarak CPython `list`/`int` nesne başlığı eliminasyonu |

| Zipf Yasası | Heaps Yasası | Sıkıştırma Kazancı |
| :---: | :---: | :---: |
| ![Zipf](docs/zipf_law.png) | ![Heaps](docs/heaps_law.png) | ![Sıkıştırma](docs/compression_comparison.png) |

📄 [benchmark_a_summary.csv](docs/benchmark_a_summary.csv)

### Deney Paketi B — Skip Pointer Performansı

| Karşılaştırma Sayısı | Latency (ms) |
| :---: | :---: |
| ![Karşılaştırma Sayısı](docs/skip_pointer_comparisons.png) | ![Latency](docs/skip_pointer_latency.png) |

📄 [benchmark_b_summary.csv](docs/benchmark_b_summary.csv)

## Katkı ve Lisans

Geliştirme süreci `dev` entegrasyon dalı, modüler özellik dalları (`feat/*`) ve Pull Request incelemeleri ile yürütülmüştür.

Bu proje akademik bilgi erişimi çalışması kapsamında eğitim amaçlı geliştirilmiştir.
