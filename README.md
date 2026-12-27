# Inverted Index Engine

**Inverted Index Engine**, büyük metin koleksiyonları üzerinde hızlı ve bellek verimli Boole araması yapabilen modüler bir Python arama motorudur. Gap + Variable Byte sıkıştırma, ⌊√P⌋ aralıklı Skip Pointer optimizasyonu, Shunting-Yard Boole sorgu motoru (`AND`, `OR`, `NOT`, parantez) ve Streamlit canlı arama arayüzü sunar.

## Ön Koşullar

- **Python:** `3.10` veya üzeri
- **Git:** Depoyu klonlamak için kurulu olmalıdır
- **Ek Sistem Bağımlılıkları:** Yok (tüm bağımlılıklar `requirements.txt` içindedir)

## Kurulum

1. Depoyu klonlayın ve proje dizinine girin:
   ```bash
   git clone [https://github.com/egerten02/inverted-index-engine.git](https://github.com/egerten02/inverted-index-engine.git)
   cd inverted-index-engine
   ```

2. Sanal ortam oluşturun ve aktifleştirin:
   ```bash
   python3 -m venv .venv
   ```
   - **Linux / macOS:**
     ```bash
     source .venv/bin/activate
     ```
   - **Windows (PowerShell):**
     ```powershell
     .venv\Scripts\Activate.ps1
     ```

3. Gerekli Python paketlerini yükleyin:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. Ortam değişkenleri: Bu proje herhangi bir API anahtarı veya `.env` dosyası gerektirmez.

## Veri Hazırlığı

- **Reuters-21578 (10.788 belge):** İlk çalıştırmada NLTK üzerinden otomatik olarak indirilir; ek işlem gerekmez.
- **Cranfield (1.400 belge, isteğe bağlı):** Yerel olarak kullanmak için `cran.all.1400` dosyasını `data/cran.all.1400` konumuna yerleştirin:
  ```bash
  mkdir -p data
  curl -L [https://ir.dcs.gla.ac.uk/resources/test_collections/cran/cran.tar.gz](https://ir.dcs.gla.ac.uk/resources/test_collections/cran/cran.tar.gz) -o data/cran.tar.gz
  tar -xzf data/cran.tar.gz -C data/
  rm data/cran.tar.gz
  ```

## Çalıştırma

### Canlı Arama Arayüzü (Streamlit)

```bash
PYTHONPATH=. streamlit run src/ui/app.py
```

*(Windows PowerShell için: `$env:PYTHONPATH="."; streamlit run src/ui/app.py`)*

**Beklenen çıktı:** Tarayıcıda `http://localhost:8501` adresinde arama arayüzü açılır. Sol menüden veri seti seçip şu örnek Boole sorgularını çalıştırabilirsiniz:

- `oil AND market`
- `bank AND (dollar OR yen)`
- `export AND NOT japan`

### Testleri Çalıştırma

```bash
pytest -v
```

### Deneysel Benchmark Scriptleri

```bash
# Deney Paketi A (Zipf, Heaps, RAM/Disk Sıkıştırma)
PYTHONPATH=. python benchmarks/laws_and_memory.py

# Deney Paketi B (Skip Pointer Latency & Karşılaştırma Sayısı)
PYTHONPATH=. python src/optimization/benchmark_latency.py
```

## Proje Yapısı

```text
inverted-index-engine/
├── README.md
├── requirements.txt
├── .gitignore
├── data/                # Yerel veri setleri ve sıkıştırılmış indeks çıktıları (.gitignore)
├── docs/                # Deney grafikleri (PNG) ve özet tablolar (CSV)
├── benchmarks/          # Deney Paketi A (laws_and_memory.py)
├── tests/               # Pytest birim ve entegrasyon testleri
└── src/
    ├── core/            # Ortak soyut arayüzler (interfaces.py) ve istisnalar (exceptions.py)
    ├── preprocessing/   # CorpusLoader (Reuters/Cranfield) ve TextPreprocessor (TR/EN)
    ├── indexing/        # InvertedIndex (Dictionary & Postings yönetimi)
    ├── compression/     # Gap Encoding + Variable Byte Codec
    ├── optimization/    # √P aralıklı SkipPointerBuilder ve benchmark_latency.py
    ├── query_engine/    # QueryParser (Shunting-Yard), Intersect ve SearchEngine
    └── ui/              # Streamlit canlı arama arayüzü (app.py)
```

## Deneysel Bulgular (Reuters-21578)

### Deney Paketi A — Dil Yasaları ve Sıkıştırma

| Metrik | Sonuç | Not |
| :--- | :--- | :--- |
| **Belge / Token / Sözlük** | 10.788 / 863.818 / 21.502 | İndeksleme süresi: 13,24 sn; toplam postings: 524.754 |
| **Zipf Yasası Uyumu** | Eğim = -1,5912, C = 25.383, R² = 0,9762 | Stop-word temizliği ve stemming sonrası yüksek güç yasası uyumu |
| **Heaps Yasası Uyumu** | k = 14,8482, b = 0,5345, R² = 0,9983 | Teorik aralıkla (0,4 ≤ b ≤ 0,6) tam uyumlu sözlük büyümesi |
| **Disk Sıkıştırma Kazancı** | **%70,33** (2,0018 MB → 0,5939 MB) | Ham `int32` postings vs. Gap + Variable Byte binary çıktı |
| **RAM Sıkıştırma Kazancı** | **%93,58** (19,8010 MB → 1,2706 MB) | Gap + VB sıkıştırmasına ek olarak CPython `list`/`int` nesne başlığı eliminasyonu |

| Zipf Yasası | Heaps Yasası | Sıkıştırma Kazancı |
| :---: | :---: | :---: |
| ![Zipf](docs/zipf_law.png) | ![Heaps](docs/heaps_law.png) | ![Sıkıştırma](docs/compression_comparison.png) |

📄 Ham özet veriler: [benchmark_a_summary.csv](docs/benchmark_a_summary.csv)

### Deney Paketi B — Skip Pointer Performansı

| Liste Boyutu (P) | Standart Karş. | Skip Karş. | Karş. Azalışı | Standart (ms) | Skip (ms) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| 100 | 97 | 97 | %0,00 | 0,0120 | 0,0166 |
| 1.000 | 961 | 781 | %18,73 | 0,1287 | 0,1408 |
| 5.000 | 4.801 | 1.765 | %63,24 | 0,6414 | 0,3172 |

| Karşılaştırma Sayısı | Latency (ms) |
| :---: | :---: |
| ![Karşılaştırma Sayısı](docs/skip_pointer_comparisons.png) | ![Latency](docs/skip_pointer_latency.png) |

📄 Ham özet veriler: [benchmark_b_summary.csv](docs/benchmark_b_summary.csv)

## Ekip Üyeleri

| Öğrenci Numarası | Ad ve Soyad | Sorumlu Olduğu Modüller |
| :--- | :--- | :--- |
| **2309111019** | Ege Eren Erten | `CorpusLoader`, `TextPreprocessor`, `InvertedIndex`, `VariableByteCodec`, Deney Paketi A, UI-Veri Seti Entegrasyonu ve Final Release |
| **2509111049** | Muhammet Enes Özdemir | `SkipPointerBuilder`, `QueryParser`, `intersect` / `SearchEngine`, Deney Paketi B ve Streamlit UI ilk sürümü |

## Katkı ve Lisans

Geliştirme süreci `dev` entegrasyon dalı, modüler özellik dalları (`feat/*`) ve Pull Request incelemeleri ile yürütülmüştür. Bu proje akademik bilgi erişimi çalışması kapsamında eğitim amaçlı geliştirilmiştir.
