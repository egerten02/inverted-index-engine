import math
import time
from typing import Dict, List, Optional, Tuple, Union

from src.core.exceptions import QuerySyntaxError
from src.core.interfaces import (
    BaseInvertedIndex,
    BaseQueryEngine,
    BaseSkipPointerBuilder,
    QueryMetrics,
    QueryResult,
    SkipEntry,
)
from src.query_engine.intersect import intersect, intersect_with_skips_detailed
from src.query_engine.query_parser import QueryParser

class SearchEngine(BaseQueryEngine):
    """
    Sorgu ön işleme + Shunting-Yard (Postfix) ayrıştırma + Inverted Index
    üzerinde Boole sorgularını (AND, OR, NOT) uçtan uca çalıştıran motor.
    """

    OPERATORS = QueryParser.OPERATORS

    def __init__(
        self,
        inverted_index: Union[BaseInvertedIndex, Dict[str, List[int]]],
        all_doc_ids: Optional[List[int]] = None,
        preprocessor=None,
        skip_builder: Optional[BaseSkipPointerBuilder] = None,
    ) -> None:
        """
        Args:
            inverted_index: {terim: sıralı_doc_id_listesi} sözlüğü.
            all_doc_ids: NOT operatörü için tüm belge ID'lerinin sıralı listesi.
                         Verilmezse indeks içindeki tüm doc_id'lerden üretilir.
            preprocessor: İsteğe bağlı metin ön işleyici (tokenize/process metodu olan).
        """
        self._index_obj: Optional[BaseInvertedIndex] = None
        self._dict_index: Optional[Dict[str, List[int]]] = None
        self._skip_cache: Dict[str, List[SkipEntry]] = {}
        self.parser = QueryParser()
        self.skip_builder = skip_builder

        if isinstance(inverted_index, BaseInvertedIndex):
            self._index_obj = inverted_index
            self.all_doc_ids = (
                sorted(set(all_doc_ids))
                if all_doc_ids is not None
                else inverted_index.get_all_doc_ids()
            )
            self.preprocessor = preprocessor or getattr(
                inverted_index, "preprocessor", None
            )
        else:
            self._dict_index = {
                k: sorted(set(v)) for k, v in inverted_index.items()
            }
            if all_doc_ids is not None:
                self.all_doc_ids = sorted(set(all_doc_ids))
            else:
                docs = set()
                for postings in self._dict_index.values():
                    docs.update(postings)
                self.all_doc_ids = sorted(docs)
            self.preprocessor = preprocessor

    def _preprocess_term(self, term: str) -> str:
        """Tek bir sorgu terimini ön işler (preprocessor varsa onu kullanır)."""
        if self.preprocessor is not None:
            if hasattr(self.preprocessor, "process"):
                tokens = self.preprocessor.process(term)
                return tokens[0] if tokens else term.strip().lower()
            if hasattr(self.preprocessor, "tokenize"):
                tokens = self.preprocessor.tokenize(term)
                return tokens[0] if tokens else term.strip().lower()
        return term.strip().lower()

    def _get_postings(self, term: str) -> List[int]:
        if self._index_obj is not None:
            return self._index_obj.get_postings(term)
        assert self._dict_index is not None
        return list(self._dict_index.get(term, []))

    def _build_skips_for_list(self, postings: List[int]) -> List[SkipEntry]:
        if self.skip_builder is not None:
            return self.skip_builder.build(postings)
        n = len(postings)
        if n < 4:
            return []
        step = math.isqrt(n)
        skips: List[SkipEntry] = []
        for idx in range(0, n - step, step):
            target = idx + step
            skips.append(
                SkipEntry(
                    source_index=idx,
                    target_index=target,
                    target_doc_id=postings[target],
                )
            )
        return skips

    def _get_skips(self, postings: List[int], term: Optional[str] = None) -> List[SkipEntry]:
        if term is not None:
            if term in self._skip_cache:
                return self._skip_cache[term]
            if self._index_obj is not None:
                skips = self._index_obj.get_skip_entries(term)
                if skips:
                    self._skip_cache[term] = skips
                    return skips
            skips = self._build_skips_for_list(postings)
            self._skip_cache[term] = skips
            return skips
        return self._build_skips_for_list(postings)

    @staticmethod
    def _union(a: List[int], b: List[int]) -> Tuple[List[int], int]:
        res: List[int] = []
        i = j = comparisons = 0
        while i < len(a) and j < len(b):
            comparisons += 1
            if a[i] == b[j]:
                res.append(a[i])
                i += 1
                j += 1
            elif a[i] < b[j]:
                res.append(a[i])
                i += 1
            else:
                res.append(b[j])
                j += 1
        res.extend(a[i:])
        res.extend(b[j:])
        return res, comparisons

    def _negate(self, postings: List[int]) -> Tuple[List[int], int]:
        res: List[int] = []
        i = j = comparisons = 0
        while i < len(self.all_doc_ids) and j < len(postings):
            comparisons += 1
            if self.all_doc_ids[i] == postings[j]:
                i += 1
                j += 1
            elif self.all_doc_ids[i] < postings[j]:
                res.append(self.all_doc_ids[i])
                i += 1
            else:
                j += 1
        res.extend(self.all_doc_ids[i:])
        return res, comparisons

    def execute(self, raw_query: str, use_skips: bool = True) -> QueryResult:
        """
        Boole sorgusunu ayrıştırır, çalıştırır ve QueryResult (doc_ids + metrikler) döner.
        """
        if not raw_query or not raw_query.strip():
            return QueryResult(
                doc_ids=[],
                metrics=QueryMetrics(latency_ms=0.0, comparisons=0, skips_used=0),
                parsed_query="",
            )

        try:
            raw_postfix = self.parser.to_postfix(raw_query)
        except ValueError as exc:
            raise QuerySyntaxError(str(exc)) from exc

        postfix = [
            tok if tok in self.OPERATORS else self._preprocess_term(tok)
            for tok in raw_postfix
        ]

        # Adil süre ölçümü için sorgudaki terimlerin skip listelerini önbelleğe al
        if use_skips:
            for tok in postfix:
                if tok not in self.OPERATORS:
                    self._get_skips(self._get_postings(tok), term=tok)

        start = time.perf_counter()
        # Yığında (postings_listesi, terim_adı_veya_None) tutulur
        stack: List[Tuple[List[int], Optional[str]]] = []
        total_comparisons = 0
        total_skips = 0

        for token in postfix:
            if token == "NOT":
                if not stack:
                    raise QuerySyntaxError("'NOT' operatörü için terim eksik.")
                operand, _ = stack.pop()
                res, cmp_cnt = self._negate(operand)
                total_comparisons += cmp_cnt
                stack.append((res, None))
            elif token == "AND":
                if len(stack) < 2:
                    raise QuerySyntaxError("'AND' operatörü için terim eksik.")
                right, right_term = stack.pop()
                left, left_term = stack.pop()
                if use_skips:
                    skips_l = self._get_skips(left, term=left_term)
                    skips_r = self._get_skips(right, term=right_term)
                    res, cmp_cnt, skips_cnt = intersect_with_skips_detailed(
                        left, right, skips_l, skips_r
                    )
                    total_skips += skips_cnt
                else:
                    res, cmp_cnt = intersect(left, right)
                total_comparisons += cmp_cnt
                stack.append((res, None))
            elif token == "OR":
                if len(stack) < 2:
                    raise QuerySyntaxError("'OR' operatörü için terim eksik.")
                right, _ = stack.pop()
                left, _ = stack.pop()
                res, cmp_cnt = self._union(left, right)
                total_comparisons += cmp_cnt
                stack.append((res, None))
            else:
                stack.append((self._get_postings(token), token))

        if len(stack) != 1:
            raise QuerySyntaxError(f"Geçersiz sorgu yapısı: {raw_query}")

        elapsed_ms = (time.perf_counter() - start) * 1000
        return QueryResult(
            doc_ids=stack[0][0],
            metrics=QueryMetrics(
                latency_ms=elapsed_ms,
                comparisons=total_comparisons,
                skips_used=total_skips,
            ),
            parsed_query=" ".join(postfix),
        )

    def search(self, raw_query: str, use_skips: bool = False) -> Tuple[List[int], int]:
        """Geriye dönük uyumlu kısa arama arayüzü."""
        try:
            result = self.execute(raw_query, use_skips=use_skips)
        except QuerySyntaxError as exc:
            raise ValueError(str(exc)) from exc
        return result.doc_ids, result.metrics.comparisons