from dataclasses import dataclass

from errors import GlowError
from lexer import Lexer, Token


@dataclass(frozen=True)
class Program:
    led_count: int
    statements: list[object]
    line: int
    column: int


@dataclass(frozen=True)
class SetColor:
    target: int | None
    color: str
    line: int
    column: int


@dataclass(frozen=True)
class SetBrightness:
    target: int | None
    brightness: int
    line: int
    column: int


@dataclass(frozen=True)
class TurnOn:
    target: int | None
    line: int
    column: int


@dataclass(frozen=True)
class TurnOff:
    target: int | None
    line: int
    column: int


@dataclass(frozen=True)
class Wait:
    duration: int
    unit: str
    line: int
    column: int


@dataclass(frozen=True)
class Repeat:
    count: int
    body: list[object]
    line: int
    column: int


class Parser:
    EXPECTED_LABELS = {
        "LEDS": "leds",
        "SET": "set",
        "COLOR": "color",
        "BRIGHTNESS": "brightness",
        "ON": "on",
        "OFF": "off",
        "WAIT": "wait",
        "REPEAT": "repeat",
        "ALL": "all",
        "TIME_UNIT": "ms or s",
        "INTEGER": "integer",
        "COLOR_LITERAL": "color literal (#RRGGBB)",
        "SEMI": ";",
        "LBRACE": "{",
        "RBRACE": "}",
        "PERCENT": "%",
    }

    def __init__(self, lexer: Lexer) -> None:
        self.lexer = lexer
        self.token = self.lexer.next_token()

    def _eat(self, kind: str) -> Token:
        if self.token.kind == kind:
            current = self.token
            self.token = self.lexer.next_token()
            return current
        label = self.EXPECTED_LABELS.get(kind, kind)
        raise GlowError("syntax", f"expected '{label}'", self.token.line, self.token.column)

    def parse(self) -> Program:
        leds_token = self._eat("LEDS")
        count_token = self._eat("INTEGER")
        self._eat("SEMI")
        statements = self._parse_statements(stop_kinds=("EOF",))
        return Program(int(count_token.value), statements, leds_token.line, leds_token.column)

    def _parse_statements(self, stop_kinds: tuple[str, ...]) -> list[object]:
        statements = []
        while self.token.kind not in stop_kinds:
            statements.append(self._parse_statement())
        return statements

    def _parse_statement(self) -> object:
        kind = self.token.kind
        if kind == "SET":
            return self._parse_set()
        if kind == "ON":
            return self._parse_turn_on()
        if kind == "OFF":
            return self._parse_turn_off()
        if kind == "WAIT":
            return self._parse_wait()
        if kind == "REPEAT":
            return self._parse_repeat()
        raise GlowError(
            "syntax",
            f"unexpected token '{self.token.value}'",
            self.token.line,
            self.token.column,
        )

    def _parse_target(self) -> int | None:
        if self.token.kind == "ALL":
            self._eat("ALL")
            return None
        if self.token.kind == "INTEGER":
            token = self._eat("INTEGER")
            return int(token.value)
        raise GlowError(
            "syntax",
            "expected 'all' or LED index",
            self.token.line,
            self.token.column,
        )

    def _parse_set(self) -> SetColor | SetBrightness:
        start = self._eat("SET")
        target = self._parse_target()
        if self.token.kind == "COLOR":
            self._eat("COLOR")
            color_token = self._eat("COLOR_LITERAL")
            self._eat("SEMI")
            return SetColor(target, str(color_token.value), start.line, start.column)
        if self.token.kind == "BRIGHTNESS":
            self._eat("BRIGHTNESS")
            value_token = self._eat("INTEGER")
            self._eat("PERCENT")
            self._eat("SEMI")
            return SetBrightness(target, int(value_token.value), start.line, start.column)
        raise GlowError(
            "syntax",
            "expected 'color' or 'brightness'",
            self.token.line,
            self.token.column,
        )

    def _parse_turn_on(self) -> TurnOn:
        start = self._eat("ON")
        target = self._parse_target()
        self._eat("SEMI")
        return TurnOn(target, start.line, start.column)

    def _parse_turn_off(self) -> TurnOff:
        start = self._eat("OFF")
        target = self._parse_target()
        self._eat("SEMI")
        return TurnOff(target, start.line, start.column)

    def _parse_wait(self) -> Wait:
        start = self._eat("WAIT")
        duration_token = self._eat("INTEGER")
        unit_token = self._eat("TIME_UNIT")
        self._eat("SEMI")
        return Wait(int(duration_token.value), str(unit_token.value), start.line, start.column)

    def _parse_repeat(self) -> Repeat:
        start = self._eat("REPEAT")
        count_token = self._eat("INTEGER")
        self._eat("LBRACE")
        body = self._parse_statements(stop_kinds=("RBRACE", "EOF"))
        if self.token.kind == "EOF":
            raise GlowError(
                "syntax",
                "unclosed block, expected '}'",
                self.token.line,
                self.token.column,
            )
        self._eat("RBRACE")
        return Repeat(int(count_token.value), body, start.line, start.column)
