from dataclasses import dataclass

from errors import GlowError


@dataclass(frozen=True)
class Token:
    kind: str
    value: object
    line: int
    column: int


class Lexer:
    KEYWORDS = {
        "leds": "LEDS",
        "set": "SET",
        "color": "COLOR",
        "brightness": "BRIGHTNESS",
        "on": "ON",
        "off": "OFF",
        "wait": "WAIT",
        "repeat": "REPEAT",
        "all": "ALL",
        "ms": "TIME_UNIT",
        "s": "TIME_UNIT",
    }

    SINGLE_CHARS = {
        ";": "SEMI",
        "{": "LBRACE",
        "}": "RBRACE",
        "%": "PERCENT",
    }

    HEX_DIGITS = frozenset("0123456789abcdefABCDEF")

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

    def _skip_comment(self) -> None:
        while (ch := self._current()) is not None and ch != "\n":
            self._advance()

    def _read_integer(self) -> Token:
        line, column = self.line, self.column
        digits = []
        while (ch := self._current()) is not None and "0" <= ch <= "9":
            digits.append(ch)
            self._advance()
        return Token("INTEGER", int("".join(digits)), line, column)

    def _read_color(self) -> Token:
        line, column = self.line, self.column
        self._advance()
        chars = []
        while (ch := self._current()) is not None and (ch.isalnum() or ch == "_"):
            chars.append(ch)
            self._advance()
        raw = "".join(chars)
        if len(raw) != 6 or any(ch not in self.HEX_DIGITS for ch in raw):
            raise GlowError("lexical", f"invalid color literal '#{raw}'", line, column)
        return Token("COLOR_LITERAL", f"#{raw.upper()}", line, column)

    def _read_word(self) -> Token:
        line, column = self.line, self.column
        chars = []
        while (ch := self._current()) is not None and (ch.isalpha() or ch == "_"):
            chars.append(ch)
            self._advance()
        word = "".join(chars)
        kind = self.KEYWORDS.get(word)
        if kind is None:
            raise GlowError("lexical", f"unknown keyword '{word}'", line, column)
        return Token(kind, word, line, column)

    def next_token(self) -> Token:
        while (ch := self._current()) is not None:
            if ch in (" ", "\t", "\n", "\r"):
                self._advance()
                continue

            if ch == "/" and self._peek() == "/":
                self._skip_comment()
                continue

            if "0" <= ch <= "9":
                return self._read_integer()

            if ch == "#":
                return self._read_color()

            if ch.isalpha() or ch == "_":
                return self._read_word()

            if ch in self.SINGLE_CHARS:
                line, column = self.line, self.column
                self._advance()
                return Token(self.SINGLE_CHARS[ch], ch, line, column)

            raise GlowError("lexical", f"unexpected character '{ch}'", self.line, self.column)

        return Token("EOF", None, self.line, self.column)

    def tokenize(self) -> list[Token]:
        tokens = []
        while True:
            token = self.next_token()
            tokens.append(token)
            if token.kind == "EOF":
                return tokens
