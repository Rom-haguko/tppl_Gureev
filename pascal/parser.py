from dataclasses import dataclass

from errors import PascalError
from lexer import Lexer, Token

# корень
@dataclass(frozen=True)
class Program:
    block: "Block"

# блок BEGIN END .
@dataclass(frozen=True)
class Block:
    statements: list[object]

# присваивание 
@dataclass(frozen=True)
class Assign:
    name: str
    expr: object # общий базовый тип

# переменная 
@dataclass(frozen=True)
class Var:
    token: Token

# число 
@dataclass(frozen=True)
class Num:
    value: int | float

# операция с двумя числами 
@dataclass(frozen=True)
class BinOp:
    left: object
    op: Token
    right: object

# унарный плюс минус 
@dataclass(frozen=True)
class UnaryOp:
    op: Token
    expr: object

# пустая коробка ("; ;", "BEGIN END .")
@dataclass(frozen=True)
class Empty:
    pass

@dataclass(frozen=True)
class Print:
    expr: object


class Parser:
    EXPECTED_LABELS = {
        "BEGIN": "BEGIN",
        "END": "END",
        "ID": "identifier",
        "ASSIGN": ":=",
        "SEMI": ";",
        "LPAREN": "(",
        "RPAREN": ")",
        "DOT": ".",
        "MOD": "%",
        "PRINT": "PRINT",
    }

    def __init__(self, lexer: Lexer) -> None:
        self.lexer = lexer
        self.token = self.lexer.next_token()

    # перейти к след токену и проверить 
    def _eat(self, kind: str) -> Token:
        if self.token.kind == kind:
            current = self.token
            self.token = self.lexer.next_token()
            return current
        label = self.EXPECTED_LABELS.get(kind, kind)
        raise PascalError("syntax", f"expected '{label}'", self.token.line, self.token.column)

    def parse(self) -> Program:
        block = self._complex_statement()
        self._eat("DOT")
        if self.token.kind != "EOF":
            raise PascalError(
                "syntax",
                f"unexpected token '{self.token.value}'",
                self.token.line,
                self.token.column,
            )
        return Program(block)

    def _complex_statement(self) -> Block:
        self._eat("BEGIN")
        statements = self._statement_list() # список всех операторов внутри блока
        self._eat("END")
        return Block(statements)
    
    def _statement_list(self) -> list[object]:
        statements = [self._statement()]
        while self.token.kind == "SEMI":
            self._eat("SEMI")
            statements.append(self._statement())
        if self.token.kind not in ("END", "EOF"):
            raise PascalError("syntax", "expected ';'", self.token.line, self.token.column)
        return statements
    
    def _statement(self) -> object:
        if self.token.kind == "BEGIN":
            return self._complex_statement() 
        if self.token.kind == "PRINT":
            return self._print_statement()
        if self.token.kind == "ID":
            return self._assignment() 
        if self.token.kind in ("SEMI", "END"):
            return Empty() # пустота 
        if self.token.kind == "EOF":
            raise PascalError("syntax", "unexpected end of file", self.token.line, self.token.column)
        raise PascalError(
            "syntax",
            f"unexpected token '{self.token.value}'",
            self.token.line,
            self.token.column,
        )
    
    def _print_statement(self) -> Print:
        self._eat("PRINT")
        return Print(self._expr())


    def _assignment(self) -> Assign:
        var_token = self._eat("ID")
        self._eat("ASSIGN")
        return Assign(str(var_token.value), self._expr())

    def _expr(self) -> object:
        node = self._term()
        while self.token.kind == "OPERATOR" and self.token.value in ("+", "-"):
            op = self._eat("OPERATOR")
            node = BinOp(node, op, self._term())
        return node

    def _term(self) -> object:
        node = self._factor()
        while self.token.kind in ("OPERATOR", "MOD"):
            if self.token.kind == "OPERATOR" and self.token.value not in ("*", "/"):
                break
            op = self._eat(self.token.kind)
            node = BinOp(node, op, self._factor())
        return node
    
    def _factor(self) -> object:
        tok = self.token
        if tok.kind == "OPERATOR" and tok.value in ("+", "-"):
            self._eat("OPERATOR")
            return UnaryOp(tok, self._factor())
        if tok.kind == "NUMBER":
            self._eat("NUMBER")
            return Num(tok.value)
        if tok.kind == "LPAREN":
            self._eat("LPAREN")
            node = self._expr()
            self._eat("RPAREN")
            return node
        if tok.kind == "ID":
            return Var(self._eat("ID"))
        if tok.kind == "EOF":
            raise PascalError("syntax", "unexpected end of file", tok.line, tok.column)
        raise PascalError("syntax", f"unexpected token '{tok.value}'", tok.line, tok.column)

