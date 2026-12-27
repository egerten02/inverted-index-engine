from pathlib import Path
from typing import Dict, Tuple

import streamlit as st

from src.compression.vb_codec import VariableByteCodec
from src.core.exceptions import CorpusLoadError, QuerySyntaxError
from src.core.interfaces import Document
from src.indexing.inverted_index import InvertedIndex
from src.preprocessing.corpus_loader import CranfieldLoader, ReutersLoader
from src.preprocessing.preprocessor import TextPreprocessor
from src.query_engine.search_engine import SearchEngine

REUTERS_INDEX_DIR = Path("data/reuters_compressed_index")
DEFAULT_CRANFIELD_PATH = Path("data/cran.all.1400")

SAMPLE_DOCS = [
    Document(1, "Ters Dizin Motoru", "Python ile bilgi erişimi ve ters dizin (inverted index) motoru geliştirme"),
    Document(2, "Sıralama Algoritmaları", "Bilgi erişimi sistemlerinde TF-IDF ve BM25 sıralama algoritmaları"),
    Document(3, "Streamlit Arayüzü", "Python ve Streamlit kullanarak canlı arama motoru arayüzü oluşturma"),
    Document(4, "Skip Pointer Optimizasyonu", "Skip pointer optimizasyonu ile hızlı boolean intersect sorguları"),
    Document(5, "Shunting-Yard Ayrıştırıcısı", "Shunting-Yard algoritması ile boolean sorgu ayrıştırma (AND, OR, NOT)"),
    Document(6, "Variable Byte Kodlama", "Veri sıkıştırma için Variable Byte (VB) kodlama ve bellek kazancı"),
]

@st.cache_resource(show_spinner=False)
def load_engine(
    dataset_name: str, cranfield_path: str = str(DEFAULT_CRANFIELD_PATH)
) -> Tuple[SearchEngine, InvertedIndex, Dict[int, Document]]:
    """
    Seçilen veri setini yükler, InvertedIndex + SearchEngine kurar ve RAM'de önbellekler.
    """
    lang = "tr" if dataset_name.startswith("Demo") else "en"
    preprocessor = TextPreprocessor(
        language=lang,
        stemmer_type="snowball",
        remove_stopwords=True,
    )
    codec = VariableByteCodec(use_gap_encoding=True)
    index = InvertedIndex(preprocessor=preprocessor, codec=codec)
    doc_store: Dict[int, Document] = {}

    if dataset_name == "Reuters-21578 (10.788 Belge)":
        loader = ReutersLoader(auto_download=True)
        for doc in loader.load():
            doc_store[doc.doc_id] = doc

        if (REUTERS_INDEX_DIR / "postings.bin").exists():
            index.load(str(REUTERS_INDEX_DIR))
        else:
            for doc in doc_store.values():
                index.add_document(doc)
            REUTERS_INDEX_DIR.mkdir(parents=True, exist_ok=True)
            index.save(str(REUTERS_INDEX_DIR))

    elif dataset_name == "Cranfield (1.400 Belge)":
        loader = CranfieldLoader(cranfield_path)
        for doc in loader.load():
            doc_store[doc.doc_id] = doc
            index.add_document(doc)

    else:
        for doc in SAMPLE_DOCS:
            doc_store[doc.doc_id] = doc
            index.add_document(doc)

    engine = SearchEngine(inverted_index=index, preprocessor=preprocessor)
    return engine, index, doc_store

def main() -> None:
    st.set_page_config(
        page_title="Inverted Index Engine - Canlı Demo",
        page_icon="🔍",
        layout="wide",
    )

    st.title("🔍 Inverted Index Engine — Canlı Demo")
    st.caption(
        "Uçtan uca Boolean sorgu motoru ('AND', 'OR', 'NOT', parantez) - "
        "Gap + Variable Byte sıkıştırma ve Skip Pointer kıyaslaması"
    )

    with st.sidebar:
        st.header("Veri Seti")
        dataset_name = st.selectbox(
            "Koleksiyon seçin:",
            [
                "Reuters-21578 (10.788 Belge)",
                "Cranfield (1.400 Belge)",
                "Demo (6 Türkçe Belge)",
            ],
        )

        cranfield_path = str(DEFAULT_CRANFIELD_PATH)
        # if dataset_name == "Cranfield (1.400 Belge)":
        #    cranfield_path = st.text_input(
        #        "Cranfield dosya yolu:", value=str(DEFAULT_CRANFIELD_PATH)
        #    )

        max_results = st.slider("Gösterilecek maks. sonuç", 10, 100, 20, step=10)
        st.divider()

    try:
        with st.spinner(f"{dataset_name} yükleniyor..."):
            engine, index, doc_store = load_engine(dataset_name, cranfield_path)
    except CorpusLoadError as err:
        st.error(f"Veri seti yüklenemedi: {err}")
        return

    with st.sidebar:
        st.metric("Toplam Belge", f"{len(doc_store):,}")
        st.metric("Sözlük Boyutu (M)", f"{index.get_vocabulary_size():,}")
        st.divider()
        st.subheader("Örnek Sorgular")
        if dataset_name.startswith("Reuters"):
            st.code("oil AND market", language="text")
            st.code("bank AND (dollar OR yen)", language="text")
            st.code("export AND NOT japan", language="text")
        elif dataset_name.startswith("Cranfield"):
            st.code("flow AND pressure", language="text")
            st.code("wing AND (boundary OR layer)", language="text")
            st.code("shock AND NOT supersonic", language="text")
        else:
            st.code("python AND arama", language="text")
            st.code("bilgi OR skip", language="text")
            st.code("python AND NOT streamlit", language="text")

    query = st.text_input(
        "Boolean sorgunuzu girin:",
        placeholder="Örn: oil AND (market OR price)",
    )

    if st.button("Ara", type="primary") or query:
        if not query.strip():
            st.warning("Lütfen bir arama sorgusu girin.")
            return

        try:
            res_with_skips = engine.execute(query, use_skips=True)
            res_no_skips = engine.execute(query, use_skips=False)
        except (QuerySyntaxError, ValueError) as err:
            st.error(f"Sorgu sözdizimi hatası: {err}")
            return

        st.caption(f"**Postfix (RPN):** `{res_with_skips.parsed_query}`")

        # Skip Pointer Açık vs. Kapalı Canlı Karşılaştırma
        cmp_on = res_with_skips.metrics.comparisons
        cmp_off = res_no_skips.metrics.comparisons
        saving_pct = ((cmp_off - cmp_on) / cmp_off * 100) if cmp_off > 0 else 0.0

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Bulunan Belge", f"{len(res_with_skips.doc_ids):,}")
        c2.metric(
            "Karşılaştırma (Skip AÇIK)",
            f"{cmp_on:,}",
            delta=f"-{saving_pct:.1f}% daha az" if cmp_on < cmp_off else "0%",
            delta_color="normal",
        )
        c3.metric("Karşılaştırma (Skip KAPALI)", f"{cmp_off:,}")
        c4.metric(
            "Süre (Açık / Kapalı)",
            f"{res_with_skips.metrics.latency_ms:.3f} ms",
            delta=f"Kapalı: {res_no_skips.metrics.latency_ms:.3f} ms | {res_with_skips.metrics.skips_used} atlama",
            delta_color="off",
        )

        st.divider()

        doc_ids = res_with_skips.doc_ids
        if not doc_ids:
            st.info("Bu sorguyla eşleşen belge bulunamadı.")
            return

        shown = doc_ids[:max_results]
        st.subheader(f"Sonuçlar (İlk {len(shown)} / {len(doc_ids):,})")

        for doc_id in shown:
            doc = doc_store.get(doc_id)
            if doc is None:
                st.markdown(f"**[Doc {doc_id}]**")
                continue
            snippet = doc.content[:260] + ("..." if len(doc.content) > 260 else "")
            with st.expander(f"[Doc {doc.doc_id}] {doc.title or 'Başlıksız Belge'}"):
                st.write(doc.content)
            st.caption(snippet)

if __name__ == "__main__":
    main()