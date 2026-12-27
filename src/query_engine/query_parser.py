from typing import List


class QueryParser:
    """
    Shunting-Yard algoritması ile Boole sorgularını (AND, OR, NOT, parantez)
    Infix gösteriminden Postfix (RPN) gösterimine dönüştüren ayrıştırıcı.
    """

    PRECEDENCE = {
        "NOT": 3,
        "AND": 2,
        "OR": 1,
    }
    RIGHT_ASSOCIATIVE = {"NOT"}
    OPERATORS = {"AND", "OR", "NOT"}

    def tokenize(self, raw_query: str) -> List[str]:
        """Ham sorguyu operatör, parantez ve terim token'larına ayırır."""
        spaced = raw_query.replace("(", " ( ").replace(")", " ) ")
        tokens = []
        for token in spaced.split():
            upper = token.upper()
            if upper in self.OPERATORS:
                tokens.append(upper)
            else:
                tokens.append(token)
        return tokens

    def to_postfix(self, raw_query: str) -> List[str]:
        """Infix Boole sorgusunu Shunting-Yard ile Postfix token listesine çevirir."""
        tokens = self.tokenize(raw_query)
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
                op_stack.pop()  # '(' karakterini at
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