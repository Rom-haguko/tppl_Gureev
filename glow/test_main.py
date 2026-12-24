import os
import threading
from pathlib import Path

import pytest

from device import SerialDevice
from errors import DeviceError, GlowError, SemanticError
from interpreter import Interpreter, LedState
from lexer import Lexer
from main import main, run_source
from parser import Parser
from semantic import MAX_WAIT_MS, SemanticAnalyzer


class FakeDevice:
    def __init__(self, fail_on_frame: int | None = None) -> None:
        self.frames: list[str] = []
        self.fail_on_frame = fail_on_frame

    def send_frame(self, frame: str) -> str:
        self.frames.append(frame)
        if self.fail_on_frame is not None and len(self.frames) == self.fail_on_frame:
            raise DeviceError("device rejected frame")
        return "OK"


def test_tokenize_valid_program() -> None:
    source = (
        "// blink test\n"
        "leds 8;\n"
        "set all color #ff00aa;\n"
        "set 0 brightness 50%;\n"
        "repeat 2 {\n"
        "    on 0;\n"
        "    wait 500ms;\n"
        "    off all;\n"
        "    wait 1 s;\n"
        "}\n"
    )
    tokens = Lexer(source).tokenize()
    kinds = [t.kind for t in tokens]
    assert kinds == [
        "LEDS", "INTEGER", "SEMI",
        "SET", "ALL", "COLOR", "COLOR_LITERAL", "SEMI",
        "SET", "INTEGER", "BRIGHTNESS", "INTEGER", "PERCENT", "SEMI",
        "REPEAT", "INTEGER", "LBRACE",
        "ON", "INTEGER", "SEMI",
        "WAIT", "INTEGER", "TIME_UNIT", "SEMI",
        "OFF", "ALL", "SEMI",
        "WAIT", "INTEGER", "TIME_UNIT", "SEMI",
        "RBRACE",
        "EOF",
    ]
    assert tokens[6].value == "#FF00AA"
    assert tokens[21].value == 500
    assert tokens[22].value == "ms"
    assert tokens[28].value == 1
    assert tokens[29].value == "s"


@pytest.mark.parametrize(
    ("source", "expected_line", "expected_col"),
    [
        ("leds 1;\nset 0 color #FFF;", 2, 13),
        ("leds 1;\nset 0 color #1234567;", 2, 13),
        ("leds 1;\nset 0 color #GGGGGG;", 2, 13),
        ("LEDS 1;", 1, 1),
        ("leds 1;\nunknown 0;", 2, 1),
        ("leds 1;\n@;", 2, 1),
        ("leds 1;\n/ 2;", 2, 1),
    ],
)
def test_lexer_errors_with_position(source: str, expected_line: int, expected_col: int) -> None:
    with pytest.raises(GlowError) as exc_info:
        Lexer(source).tokenize()
    err = exc_info.value
    assert err.category == "lexical"
    assert err.line == expected_line
    assert err.column == expected_col


@pytest.mark.parametrize(
    ("source", "expected_line", "expected_col"),
    [
        ("set 0 color #FF0000;", 1, 1),
        ("leds 2\non 0;", 2, 1),
        ("leds 2;\nset 0 color #FF0000\non 0;", 3, 1),
        ("leds 2;\nset color #FF0000;", 2, 5),
        ("leds 2;\nset 0 on #FF0000;", 2, 7),
        ("leds 2;\nrepeat 2 {\n  on 0;\n", 4, 1),
        ("leds 2;\n};", 2, 1),
    ],
)
def test_syntax_errors_with_position(source: str, expected_line: int, expected_col: int) -> None:
    with pytest.raises(GlowError) as exc_info:
        Parser(Lexer(source)).parse()
    err = exc_info.value
    assert err.category == "syntax"
    assert err.line == expected_line
    assert err.column == expected_col


def test_semantic_index_out_of_range() -> None:
    source = "leds 3;\non 3;\noff 5;\nset 4 color #FF0000;\n"
    with pytest.raises(SemanticError) as exc_info:
        run_source(source)
    errors = exc_info.value.errors
    assert len(errors) == 3
    assert "Строка 2: индекс светодиода 3 вне диапазона 0..2" in errors[0]
    assert "Строка 3: индекс светодиода 5 вне диапазона 0..2" in errors[1]
    assert "Строка 4: индекс светодиода 4 вне диапазона 0..2" in errors[2]


def test_semantic_invalid_brightness_and_multiple_errors_on_line() -> None:
    source = "leds 3;\nset 5 brightness 150%;\n"
    with pytest.raises(SemanticError) as exc_info:
        run_source(source)
    assert exc_info.value.errors == [
        "Строка 2: индекс светодиода 5 вне диапазона 0..2",
        "Строка 2: яркость 150% вне диапазона 0-100%",
    ]


def test_semantic_zero_leds() -> None:
    source = "leds 0;\nset all color #FF0000;\n"
    with pytest.raises(SemanticError) as exc_info:
        run_source(source)
    assert len(exc_info.value.errors) == 1
    assert "Строка 1" in exc_info.value.errors[0]


def test_semantic_wait_limit() -> None:
    source = f"leds 1;\nwait {MAX_WAIT_MS + 1}ms;\nwait 61s;\n"
    with pytest.raises(SemanticError) as exc_info:
        run_source(source)
    assert len(exc_info.value.errors) == 2
    assert "Строка 2" in exc_info.value.errors[0]
    assert "Строка 3" in exc_info.value.errors[1]


def test_semantic_checks_body_of_repeat_zero() -> None:
    source = "leds 2;\nrepeat 0 {\n  on 5;\n  set 0 brightness 200%;\n}\n"
    with pytest.raises(SemanticError) as exc_info:
        run_source(source)
    assert len(exc_info.value.errors) == 2
    assert "Строка 3" in exc_info.value.errors[0]
    assert "Строка 4" in exc_info.value.errors[1]


def test_semantic_more_than_eight_leds_allowed() -> None:
    source = "leds 10;\nset 9 color #112233;\non 9;\n"
    result = run_source(source)
    assert len(result.final_state) == 10
    assert result.final_state[9].is_on is True
    assert result.final_state[9].color_hex == "#112233"
    assert len(result.frames[-1]) == 1 + 10 * 6
    assert result.frames[-1].endswith("112233")


def test_spec_single_led_trace_and_frames() -> None:
    source = "leds 1;\nset 0 color #FF0000;\non 0;\nwait 500ms;\noff 0;\n"
    result = run_source(source)
    formatted = [entry.format() for entry in result.trace]
    assert formatted == [
        "0ms: LED 0 off, color #000000, brightness 100%",
        "0ms: LED 0 off, color #FF0000, brightness 100%",
        "0ms: LED 0 on, color #FF0000, brightness 100%",
        "500ms: LED 0 off, color #FF0000, brightness 100%",
    ]
    assert result.total_time_ms == 500
    assert result.frames == [
        "F" + "000000" * 8,
        "F" + "000000" * 8,
        "FFF0000" + "000000" * 7,
        "F" + "000000" * 8,
    ]


def test_color_and_brightness_preserved_after_off_and_on() -> None:
    source = (
        "leds 1;\n"
        "set 0 color #123456;\n"
        "set 0 brightness 50%;\n"
        "on 0;\n"
        "off 0;\n"
        "on 0;\n"
    )
    result = run_source(source)
    led = result.final_state[0]
    assert led.is_on is True
    assert led.color_hex == "#123456"
    assert led.brightness == 50
    assert led.effective_rgb == (9, 26, 43)


def test_brightness_ceiling_rounding() -> None:
    led = LedState(is_on=True, red=255, green=1, blue=0, brightness=50)
    assert led.effective_rgb == (128, 1, 0)
    assert led.effective_hex == "800100"

    led_zero = LedState(is_on=True, red=255, green=255, blue=255, brightness=0)
    assert led_zero.effective_rgb == (0, 0, 0)


def test_repeat_zero_and_nested_loops() -> None:
    source = (
        "leds 2;\n"
        "repeat 0 {\n"
        "  on 0;\n"
        "  wait 100ms;\n"
        "}\n"
        "repeat 2 {\n"
        "  repeat 3 {\n"
        "    on 1;\n"
        "    wait 10ms;\n"
        "    off 1;\n"
        "  }\n"
        "}\n"
    )
    result = run_source(source)
    assert result.final_state[0].is_on is False
    assert result.final_state[1].is_on is False
    assert result.total_time_ms == 60
    assert len(result.trace) == 1 + 2 * 3 * 2


def test_time_accumulation_ms_and_s_and_zero() -> None:
    source = "leds 1;\nwait 0ms;\nwait 250ms;\nwait 1s;\nwait 750 ms;\non 0;\n"
    result = run_source(source)
    assert result.total_time_ms == 2000
    assert result.trace[-1].timestamp_ms == 2000


def test_all_target_single_atomic_action() -> None:
    source = (
        "leds 3;\n"
        "set all color #00FF00;\n"
        "set all brightness 50%;\n"
        "on all;\n"
        "wait 100ms;\n"
        "off all;\n"
    )
    result = run_source(source)
    assert len(result.trace) == 5
    on_snapshot = result.trace[3]
    assert all(led.is_on and led.color_hex == "#00FF00" and led.brightness == 50 for led in on_snapshot.leds)
    assert result.frames[3] == "F" + "008000" * 3 + "000000" * 5
    assert all(not led.is_on for led in result.final_state)


def test_interpreter_device_mode_sends_frames_and_sleeps() -> None:
    source = "leds 1;\nset 0 color #FF0000;\non 0;\nwait 200ms;\nwait 0ms;\noff 0;\n"
    program = Parser(Lexer(source)).parse()
    SemanticAnalyzer().check(program)

    fake_device = FakeDevice()
    sleeps: list[float] = []
    result = Interpreter(device=fake_device, sleep_fn=sleeps.append).interpret(program)

    assert fake_device.frames == result.frames
    assert sleeps == [0.2]


def test_serial_device_with_pty_ok_and_err() -> None:
    master_fd, slave_fd = os.openpty()
    slave_name = os.ttyname(slave_fd)

    def responder() -> None:
        os.write(master_fd, b"\n\xffboot\nREADY\n")
        for reply in (b"READY\nOK\n", b"ERR\n"):
            buf = b""
            while not buf.endswith(b"\n"):
                chunk = os.read(master_fd, 64)
                if not chunk:
                    return
                buf += chunk
            os.write(master_fd, reply)

    thread = threading.Thread(target=responder, daemon=True)
    thread.start()
    try:
        with SerialDevice(slave_name, timeout=1.0, ready_timeout=0.5) as dev:
            assert dev.send_frame("F" + "FF0000" * 8) == "OK"
            with pytest.raises(DeviceError, match="ERR"):
                dev.send_frame("BAD")
    finally:
        thread.join(timeout=2.0)
        os.close(master_fd)
        os.close(slave_fd)


def test_serial_device_timeout_and_errors() -> None:
    with pytest.raises(DeviceError):
        SerialDevice("/nonexistent/glow/port").open()

    dev = SerialDevice("/dev/null")
    with pytest.raises(DeviceError):
        dev.send_frame("F" + "000000" * 8)
    with pytest.raises(DeviceError):
        dev._readline(0.1)

    master_fd, slave_fd = os.openpty()
    slave_name = os.ttyname(slave_fd)
    try:
        with pytest.raises(DeviceError, match="unsupported baudrate"):
            SerialDevice(slave_name, baudrate=12345).open()

        with SerialDevice(slave_name, timeout=0.05, ready_timeout=0.05) as silent_dev:
            with pytest.raises(DeviceError, match="no response"):
                silent_dev.send_frame("F" + "000000" * 8)
    finally:
        os.close(master_fd)
        os.close(slave_fd)


def test_cli_simulation_and_frames(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    program_file = tmp_path / "prog.glow"
    program_file.write_text("leds 1;\nset 0 color #FF0000;\non 0;\nwait 500ms;\noff 0;\n", encoding="utf-8")

    code = main([str(program_file), "--frames"])
    out, err = capsys.readouterr()
    assert code == 0
    assert err == ""
    assert "0ms: LED 0 off, color #000000, brightness 100%" in out
    assert "500ms: LED 0 off, color #FF0000, brightness 100%" in out
    assert "Total time: 500ms" in out
    assert "FFF0000" + "000000" * 7 in out


def test_cli_device_mode_pty(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    program_file = tmp_path / "prog.glow"
    program_file.write_text("leds 1;\non 0;\n", encoding="utf-8")

    master_fd, slave_fd = os.openpty()
    slave_name = os.ttyname(slave_fd)

    def responder() -> None:
        os.write(master_fd, b"READY\n")
        for _ in range(2):
            buf = b""
            while not buf.endswith(b"\n"):
                chunk = os.read(master_fd, 64)
                if not chunk:
                    return
                buf += chunk
            os.write(master_fd, b"OK\n")

    thread = threading.Thread(target=responder, daemon=True)
    thread.start()
    try:
        code = main([str(program_file), "--port", slave_name])
        out, err = capsys.readouterr()
        assert code == 0
        assert err == ""
        assert "Total time: 0ms" in out
    finally:
        thread.join(timeout=2.0)
        os.close(master_fd)
        os.close(slave_fd)


def test_cli_error_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) != 0
    capsys.readouterr()

    assert main([str(tmp_path / "missing.glow")]) == 1
    _, err = capsys.readouterr()
    assert "io:" in err

    lex_file = tmp_path / "lex.glow"
    lex_file.write_text("leds 1;\n@;\n", encoding="utf-8")
    assert main([str(lex_file)]) == 1
    _, err = capsys.readouterr()
    assert "lexical:" in err

    sem_file = tmp_path / "sem.glow"
    sem_file.write_text("leds 1;\non 5;\n", encoding="utf-8")
    assert main([str(sem_file)]) == 1
    _, err = capsys.readouterr()
    assert "Строка 2:" in err

    ok_file = tmp_path / "ok.glow"
    ok_file.write_text("leds 1;\non 0;\n", encoding="utf-8")
    assert main([str(ok_file), "--port", "/nonexistent/glow/port"]) == 1
    _, err = capsys.readouterr()
    assert "device:" in err
