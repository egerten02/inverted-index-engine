from pathlib import Path
import pytest
from src.core.exceptions import CorpusLoadError
from src.preprocessing.corpus_loader import CranfieldLoader, ReutersLoader

def test_cranfield_loader_parses_documents(tmp_path: Path) -> None:
    sample_cran = tmp_path / "cran.sample"
    sample_cran.write_text(
        ".I 1\n"
        ".T\n"
        "experimental investigation of aerodynamics\n"
        ".A\n"
        "brenckmann,m.\n"
        ".W\n"
        "the boundary layer behavior is studied in detail.\n"
        ".I 2\n"
        ".T\n"
        "supersonic flow analysis\n"
        ".W\n"
        "shock wave interactions over flat plates.\n",
        encoding="utf-8",
    )

    loader = CranfieldLoader(sample_cran)
    docs = list(loader.load())

    assert len(docs) == 2
    assert docs[0].doc_id == 1
    assert docs[0].title == "experimental investigation of aerodynamics"
    assert "boundary layer" in docs[0].content
    assert docs[1].doc_id == 2

def test_cranfield_loader_raises_on_missing_file() -> None:
    loader = CranfieldLoader("data/olmayan_dosya.txt")
    with pytest.raises(CorpusLoadError):
        list(loader.load())

def test_reuters_loader_loads_with_limit() -> None:
    # İlk çalıştırmada NLTK Reuters paketini indirip ilk 5 haberi okur
    loader = ReutersLoader(auto_download=True, limit=5)
    docs = list(loader.load())

    assert len(docs) == 5
    assert [d.doc_id for d in docs] == [1, 2, 3, 4, 5]
    assert all(len(d.content) > 0 for d in docs)