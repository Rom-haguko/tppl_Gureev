from dataclasses import dataclass # можно не писать init  

from errors import PascalError


@dataclass(frozen=True) 
class Token:
    kind: str
    value: object 
    line: int
    column: int


class Lexer:
    KEYWORDS = {"BEGIN", "END", "MOD", "PRINT"}
    SINGLE_CHARS = {
        "+": "OPERATOR",
        "-": "OPERATOR",
        "*": "OPERATOR",
        "/": "OPERATOR",
        ";": "SEMI",
        "(": "LPAREN",
        ")": "RPAREN",
        ".": "DOT",

    }

    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0
        self.line = 1
        self.column = 1

    def _current(self) -> str | None:
        return self.text[self.pos] if self.pos < len(self.text) else None
    
    def _peek(self) -> str | None:
        return self.text[self.pos + 1] if self.pos + 1 < len(self.text) else None

    def _advance(self) -> None:
        if self._current() == "\n":
            self.line += 1
            self.column = 1
        else:
            self.column += 1
        self.pos += 1

    def _is_digit(self, ch: str | None) -> bool:
        return ch is not None and "0" <= ch <= "9"
    

    def _read_number(self) -> Token:
        line, column = self.line, self.column
        chars = []
        while self._is_digit(self._current()):
            chars.append(self._current())
            self._advance()
        if self._current() == "." and self._is_digit(self._peek()):
            chars.append(".")
            self._advance()
            while self._is_digit(self._current()):
                chars.append(self._current())
                self._advance()
            return Token("NUMBER", float("".join(chars)), line, column)
        return Token("NUMBER", int("".join(chars)), line, column)


    def _read_word(self) -> Token:
        line, column = self.line, self.column
        chars = []
        while (ch := self._current()) is not None and (ch.isalnum() or ch == "_"):
            chars.append(ch)
            self._advance()
        word = "".join(chars)
        upper = word.upper()
        if upper in self.KEYWORDS:
            return Token(upper, word, line, column)
        return Token("ID", word, line, column)

    def next_token(self) -> Token:
        while (ch := self._current()) is not None:
            if ch in (" ", "\t", "\n", "\r"):
                self._advance()
                continue

            if self._is_digit(ch):
                return self._read_number()

            if ch.isalpha() or ch == "_":
                return self._read_word()

            if ch == ":":
                line, column = self.line, self.column
                if self._peek() == "=":
                    self._advance()
                    self._advance()
                    return Token("ASSIGN", ":=", line, column)
                raise PascalError("lexical", "unexpected character ':'", line, column)

            if ch in self.SINGLE_CHARS:
                line, column = self.line, self.column
                self._advance()
                return Token(self.SINGLE_CHARS[ch], ch, line, column)

            raise PascalError("lexical", f"unexpected character '{ch}'", self.line, self.column)

        return Token("EOF", None, self.line, self.column)

    #для тестов
    def tokenize(self) -> list[Token]:
        tokens = []
        while True:
            token = self.next_token()
            tokens.append(token)
            if token.kind == "EOF":
                return tokens
