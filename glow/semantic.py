from errors import SemanticError
from parser import Program, Repeat, SetBrightness, SetColor, TurnOff, TurnOn, Wait

MAX_WAIT_MS = 60_000


class SemanticAnalyzer:
    def __init__(self, max_wait_ms: int = MAX_WAIT_MS) -> None:
        self.max_wait_ms = max_wait_ms

    def check(self, program: Program) -> None:
        errors: list[str] = []
        if program.led_count <= 0:
            errors.append(
                f"Строка {program.line}: количество светодиодов должно быть положительным "
                f"(получено {program.led_count})"
            )
        self._check_statements(program.statements, program.led_count, errors)
        if errors:
            raise SemanticError(errors)

    def _check_statements(
        self,
        statements: list[object],
        led_count: int,
        errors: list[str],
    ) -> None:
        for stmt in statements:
            self._check_statement(stmt, led_count, errors)

    def _check_target(
        self,
        target: int | None,
        led_count: int,
        line: int,
        errors: list[str],
    ) -> None:
        if target is None or led_count <= 0:
            return
        if target < 0 or target >= led_count:
            errors.append(
                f"Строка {line}: индекс светодиода {target} вне диапазона 0..{led_count - 1}"
            )

    def _check_statement(
        self,
        stmt: object,
        led_count: int,
        errors: list[str],
    ) -> None:
        if isinstance(stmt, SetColor):
            self._check_target(stmt.target, led_count, stmt.line, errors)
        elif isinstance(stmt, SetBrightness):
            self._check_target(stmt.target, led_count, stmt.line, errors)
            if stmt.brightness < 0 or stmt.brightness > 100:
                errors.append(
                    f"Строка {stmt.line}: яркость {stmt.brightness}% вне диапазона 0-100%"
                )
        elif isinstance(stmt, (TurnOn, TurnOff)):
            self._check_target(stmt.target, led_count, stmt.line, errors)
        elif isinstance(stmt, Wait):
            duration_ms = stmt.duration * 1000 if stmt.unit == "s" else stmt.duration
            if duration_ms > self.max_wait_ms:
                errors.append(
                    f"Строка {stmt.line}: длительность {duration_ms}ms превышает "
                    f"допустимый предел {self.max_wait_ms}ms"
                )
        elif isinstance(stmt, Repeat):
            self._check_statements(stmt.body, led_count, errors)
