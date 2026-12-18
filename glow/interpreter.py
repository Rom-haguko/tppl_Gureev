import time
from dataclasses import dataclass
from typing import Callable

from parser import Program, Repeat, SetBrightness, SetColor, TurnOff, TurnOn, Wait

PROTOCOL_LED_COUNT = 8


@dataclass
class LedState:
    is_on: bool = False
    red: int = 0
    green: int = 0
    blue: int = 0
    brightness: int = 100

    @property
    def color_hex(self) -> str:
        return f"#{self.red:02X}{self.green:02X}{self.blue:02X}"

    @property
    def effective_rgb(self) -> tuple[int, int, int]:
        if not self.is_on:
            return (0, 0, 0)
        return (
            (self.red * self.brightness + 99) // 100,
            (self.green * self.brightness + 99) // 100,
            (self.blue * self.brightness + 99) // 100,
        )

    @property
    def effective_hex(self) -> str:
        r, g, b = self.effective_rgb
        return f"{r:02X}{g:02X}{b:02X}"

    def copy(self) -> "LedState":
        return LedState(
            is_on=self.is_on,
            red=self.red,
            green=self.green,
            blue=self.blue,
            brightness=self.brightness,
        )

    def format_trace(self, index: int) -> str:
        status = "on" if self.is_on else "off"
        return f"LED {index} {status}, color {self.color_hex}, brightness {self.brightness}%"


@dataclass(frozen=True)
class TraceEntry:
    timestamp_ms: int
    leds: tuple[LedState, ...]
    indices: tuple[int, ...]

    def format(self) -> str:
        parts = " | ".join(self.leds[i].format_trace(i) for i in self.indices)
        return f"{self.timestamp_ms}ms: {parts}"


@dataclass(frozen=True)
class ExecutionResult:
    trace: list[TraceEntry]
    frames: list[str]
    total_time_ms: int
    final_state: list[LedState]


def parse_hex_color(color: str) -> tuple[int, int, int]:
    return (
        int(color[1:3], 16),
        int(color[3:5], 16),
        int(color[5:7], 16),
    )


class Interpreter:
    def __init__(
        self,
        device: object | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        protocol_led_count: int = PROTOCOL_LED_COUNT,
    ) -> None:
        self.device = device
        self.sleep_fn = sleep_fn
        self.protocol_led_count = protocol_led_count
        self.leds: list[LedState] = []
        self.time_ms = 0
        self.trace: list[TraceEntry] = []
        self.frames: list[str] = []

    def build_frame(self) -> str:
        slot_count = max(self.protocol_led_count, len(self.leds))
        colors = [led.effective_hex for led in self.leds]
        if len(colors) < slot_count:
            colors.extend(["000000"] * (slot_count - len(colors)))
        return "F" + "".join(colors)

    def _record_state(self, indices: range) -> None:
        snapshot = tuple(led.copy() for led in self.leds)
        self.trace.append(TraceEntry(self.time_ms, snapshot, tuple(indices)))
        frame = self.build_frame()
        self.frames.append(frame)
        if self.device is not None:
            self.device.send_frame(frame)

    def _target_indices(self, target: int | None) -> range:
        if target is None:
            return range(len(self.leds))
        return range(target, target + 1)

    def _execute(self, stmt: object) -> None:
        if isinstance(stmt, SetColor):
            r, g, b = parse_hex_color(stmt.color)
            indices = self._target_indices(stmt.target)
            for idx in indices:
                led = self.leds[idx]
                led.red = r
                led.green = g
                led.blue = b
            self._record_state(indices)
        elif isinstance(stmt, SetBrightness):
            indices = self._target_indices(stmt.target)
            for idx in indices:
                self.leds[idx].brightness = stmt.brightness
            self._record_state(indices)
        elif isinstance(stmt, TurnOn):
            indices = self._target_indices(stmt.target)
            for idx in indices:
                self.leds[idx].is_on = True
            self._record_state(indices)
        elif isinstance(stmt, TurnOff):
            indices = self._target_indices(stmt.target)
            for idx in indices:
                self.leds[idx].is_on = False
            self._record_state(indices)
        elif isinstance(stmt, Wait):
            duration_ms = stmt.duration * 1000 if stmt.unit == "s" else stmt.duration
            self.time_ms += duration_ms
            if self.device is not None and duration_ms > 0:
                self.sleep_fn(duration_ms / 1000.0)
        elif isinstance(stmt, Repeat):
            for _ in range(stmt.count):
                for inner in stmt.body:
                    self._execute(inner)

    def interpret(self, program: Program) -> ExecutionResult:
        self.leds = [LedState() for _ in range(program.led_count)]
        self.time_ms = 0
        self.trace = []
        self.frames = []
        self._record_state(range(len(self.leds)))
        for stmt in program.statements:
            self._execute(stmt)
        return ExecutionResult(
            trace=self.trace,
            frames=self.frames,
            total_time_ms=self.time_ms,
            final_state=[led.copy() for led in self.leds],
        )
