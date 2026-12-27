import time
from typing import Dict, List, Tuple

import streamlit as st

try:
    from src.query_engine.search_engine import SearchEngine
except ImportError:
    SearchEngine = None


SAMPLE_DOCS: Dict[int, str] = {
    1: "Python ile bilgi erişimi ve ters dizin (inverted index) motoru geliştirme",
    2: "Bilgi erişimi sistemlerinde TF-IDF ve BM25 sıralama algoritmaları",
    3: "Python ve Streamlit kullanarak canlı arama motoru arayüzü oluşturma",
    4: "Skip pointer optimizasyonu ile hızlı boolean intersect sorguları",
    5: "Shunting-Yard algoritması ile boolean sorgu ayrıştırma (AND, OR, NOT)",
    6: "Veri sıkıştırma için Variable Byte (VB) kodlama ve bellek kazancı",
}


def build_simple_index(docs: Dict[int, str]) -> Dict[str, List[int]]:
    index: Dict[str, List[int]] = {}
    for doc_id, text in docs.items():
        cleaned = (
            text.lower()
            .replace("(", " ")
            .replace(")", " ")
            .replace(",", " ")
        )
        for token in set(cleaned.split()):
            index.setdefault(token, []).append(doc_id)
    for term in index:
        index[term].sort()
    return index


def fallback_search(
    index: Dict[str, List[int]], all_doc_ids: List[int], raw_query: str
) -> Tuple[List[int], int]:
    """SearchEngine henüz dev dalında değilse çalışan basit yedek arama."""
    tokens = raw_query.replace("(", " ( ").replace(")", " ) ").split()
    if not tokens:
        return [], 0

    result = None
    op = "AND"
    comparisons = 0
    negate = False

    for token in tokens:
        upper = token.upper()
        if upper in {"AND", "OR"}:
            op = upper
        elif upper == "NOT":
            negate = True
        elif token in {"(", ")"}:
            continue
        else:
            term_docs = set(index.get(token.lower(), []))
            if negate:
                term_docs = set(all_doc_ids) - term_docs
                negate = False
            comparisons += len(term_docs) + (len(result) if result is not None else 0)
            if result is None:
                result = term_docs
            elif op == "AND":
                result = result & term_docs
            else:
                result = result | term_docs

    return sorted(result) if result is not None else [], comparisons


def main() -> None:
    st.set_page_config(
        page_title="Inverted Index Engine - Canlı Demo",
        page_icon="🔍",
        layout="centered",
    )

    st.title("🔍 Inverted Index Engine — Canlı Demo")
    st.caption("Boolean sorgu motoru (`AND`, `OR`, `NOT`, parantez) arama arayüzü")

    index = build_simple_index(SAMPLE_DOCS)
    all_doc_ids = sorted(SAMPLE_DOCS.keys())

    with st.sidebar:
        st.header("Örnek Sorgular")
        st.code("python AND arama", language="text")
        st.code("bilgi OR skip", language="text")
        st.code("python AND NOT streamlit", language="text")
        st.divider()
        st.write(f"**Toplam Belge:** {len(SAMPLE_DOCS)}")
        st.write(f"**Toplam Terim:** {len(index)}")

    query = st.text_input(
        "Boolean sorgunuzu girin:",
        placeholder="Örn: python AND arama",
    )

    if st.button("Ara", type="primary") or query:
        if not query.strip():
            st.warning("Lütfen bir arama sorgusu girin.")
            return

        start = time.perf_counter()
        try:
            if SearchEngine is not None:
                engine = SearchEngine(inverted_index=index, all_doc_ids=all_doc_ids)
                doc_ids, comparisons = engine.search(query)
            else:
                doc_ids, comparisons = fallback_search(index, all_doc_ids, query)
        except ValueError as err:
            st.error(f"Sorgu hatası: {err}")
            return

        elapsed_ms = (time.perf_counter() - start) * 1000

        col1, col2, col3 = st.columns(3)
        col1.metric("Bulunan Belge", len(doc_ids))
        col2.metric("Karşılaştırma", comparisons)
        col3.metric("Süre (ms)", f"{elapsed_ms:.3f}")

        st.divider()

        if doc_ids:
            for doc_id in doc_ids:
                st.markdown(f"**[Doc {doc_id}]** {SAMPLE_DOCS[doc_id]}")
        else:
            st.info("Bu sorguyla eşleşen belge bulunamadı.")


if __name__ == "__main__":
    main()