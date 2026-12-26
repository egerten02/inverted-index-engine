from typing import Dict, List, Optional, Tuple


class SearchEngine:
    """
    Sorgu ön işleme + Shunting-Yard (Postfix) ayrıştırma + Inverted Index
    üzerinde Boole sorgularını (AND, OR, NOT) uçtan uca çalıştıran motor.
    """

    PRECEDENCE = {"NOT": 3, "AND": 2, "OR": 1}
    RIGHT_ASSOCIATIVE = {"NOT"}
    OPERATORS = {"AND", "OR", "NOT"}

    def __init__(
        self,
        inverted_index: Dict[str, List[int]],
        all_doc_ids: Optional[List[int]] = None,
        preprocessor=None,
    ):
        """
        Args:
            inverted_index: {terim: sıralı_doc_id_listesi} sözlüğü.
            all_doc_ids: NOT operatörü için tüm belge ID'lerinin sıralı listesi.
                         Verilmezse indeks içindeki tüm doc_id'lerden üretilir.
            preprocessor: İsteğe bağlı metin ön işleyici (tokenize/process metodu olan).
        """
        self.index: Dict[str, List[int]] = {
            k: sorted(set(v)) for k, v in inverted_index.items()
        }
        if all_doc_ids is not None:
            self.all_doc_ids: List[int] = sorted(set(all_doc_ids))
        else:
            docs = set()
            for postings in self.index.values():
                docs.update(postings)
            self.all_doc_ids = sorted(docs)
        self.preprocessor = preprocessor

    def _preprocess_term(self, term: str) -> str:
        """Tek bir sorgu terimini ön işler (preprocessor varsa onu kullanır)."""
        if self.preprocessor is not None:
            if hasattr(self.preprocessor, "process"):
                tokens = self.preprocessor.process(term)
                return tokens[0] if tokens else term.lower()
            if hasattr(self.preprocessor, "tokenize"):
                tokens = self.preprocessor.tokenize(term)
                return tokens[0] if tokens else term.lower()
        return term.strip().lower()

    def _tokenize_query(self, raw_query: str) -> List[str]:
        spaced = raw_query.replace("(", " ( ").replace(")", " ) ")
        tokens: List[str] = []
        for token in spaced.split():
            upper = token.upper()
            if upper in self.OPERATORS or token in {"(", ")"}:
                tokens.append(upper)
            else:
                tokens.append(self._preprocess_term(token))
        return tokens

    def _to_postfix(self, raw_query: str) -> List[str]:
        tokens = self._tokenize_query(raw_query)
        output: List[str] = []
        op_stack: List[str] = []

        for token in tokens:
            if token == "(":
                op_stack.append(token)
            elif token == ")":
                while op_stack and op_stack[-1] != "(":
                    output.append(op_stack.pop())
                if not op_stack:
                    raise ValueError("Eşleşmeyen kapatma parantezi ')' bulundu.")
                op_stack.pop()
            elif token in self.OPERATORS:
                while (
                    op_stack
                    and op_stack[-1] in self.OPERATORS
                    and (
                        self.PRECEDENCE[op_stack[-1]] > self.PRECEDENCE[token]
                        or (
                            self.PRECEDENCE[op_stack[-1]] == self.PRECEDENCE[token]
                            and token not in self.RIGHT_ASSOCIATIVE
                        )
                    )
                ):
                    output.append(op_stack.pop())
                op_stack.append(token)
            else:
                output.append(token)

        while op_stack:
            top = op_stack.pop()
            if top == "(":
                raise ValueError("Kapatılmamış açma parantezi '(' bulundu.")
            output.append(top)

        return output

    @staticmethod
    def _intersect(a: List[int], b: List[int]) -> Tuple[List[int], int]:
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

    def search(self, raw_query: str) -> Tuple[List[int], int]:
        """
        Ham Boole sorgusunu uçtan uca çalıştırır.

        Returns:
            (eşleşen_doc_id_listesi, toplam_karşılaştırma_sayısı)
        """
        if not raw_query or not raw_query.strip():
            return [], 0

        postfix = self._to_postfix(raw_query)
        stack: List[List[int]] = []
        total_comparisons = 0

        for token in postfix:
            if token == "NOT":
                if not stack:
                    raise ValueError("'NOT' operatörü için terim eksik.")
                operand = stack.pop()
                res, cmp_cnt = self._negate(operand)
                total_comparisons += cmp_cnt
                stack.append(res)
            elif token == "AND":
                if len(stack) < 2:
                    raise ValueError("'AND' operatörü için terim eksik.")
                right = stack.pop()
                left = stack.pop()
                res, cmp_cnt = self._intersect(left, right)
                total_comparisons += cmp_cnt
                stack.append(res)
            elif token == "OR":
                if len(stack) < 2:
                    raise ValueError("'OR' operatörü için terim eksik.")
                right = stack.pop()
                left = stack.pop()
                res, cmp_cnt = self._union(left, right)
                total_comparisons += cmp_cnt
                stack.append(res)
            else:
                stack.append(list(self.index.get(token, [])))

        if len(stack) != 1:
            raise ValueError(f"Geçersiz sorgu yapısı: {raw_query}")

        return stack[0], total_comparisons