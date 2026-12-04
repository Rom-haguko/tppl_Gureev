import json
import subprocess
import sys
from pathlib import Path

import pytest

from errors import PascalError
from lexer import Lexer
from main import main, run_source


def test_example_1_empty_program():
    source = "BEGIN\nEND."
    assert run_source(source) == {}


def test_empty_statements_with_semicolons():
    source = "BEGIN ; ; END."
    assert run_source(source) == {}


def test_example_2_arithmetic():
    source = (
        "BEGIN\n"
        "    x := 2 + 3 * (2 + 3);\n"
        "    y := 2 / 2 - 2 + 3 * ((1 + 1) + (1 + 1));\n"
        "END."
    )
    assert run_source(source) == {"x": 17, "y": 11.0}


def test_example_3_nested_block():
    source = (
        "BEGIN\n"
        "    y := 2;\n"
        "    BEGIN\n"
        "        a := 3;\n"
        "        a := a;\n"
        "        b := 10 + a + 10 * y / 4;\n"
        "        c := a - b\n"
        "    END;\n"
        "    x := 11;\n"
        "END."
    )
    assert run_source(source) == {"x": 11, "y": 2}


def test_example_4_unary_and_division():
    source = (
        "BEGIN\n"
        "    a := -7 / 2;\n"
        "    b := +3 * -2;\n"
        "END."
    )
    assert run_source(source) == {"a": -3.5, "b": -6}


def test_example_5_float_literals():
    source = (
        "BEGIN\n"
        "    a := 1.5;\n"
        "    b := a * 2;\n"
        "    c := 1 / 4;\n"
        "    d := a + 1;\n"
        "    e := 4 / 2\n"
        "END."
    )
    result = run_source(source)
    assert result == {"a": 1.5, "b": 3.0, "c": 0.25, "d": 2.5, "e": 2.0}
    assert isinstance(result["b"], float)
    assert isinstance(result["e"], float)


def test_example_6_outer_scope_assignment():
    source = (
        "BEGIN\n"
        "    x := 1;\n"
        "    BEGIN\n"
        "        x := x + 1;\n"
        "        y := 10\n"
        "    END;\n"
        "    z := x\n"
        "END."
    )
    assert run_source(source) == {"x": 2, "z": 2}


def test_case_sensitivity_and_keywords():
    source = (
        "begin\n"
        "    _a := 1;\n"
        "    x := 2;\n"
        "    X := 3;\n"
        "    Begin\n"
        "        x := x + _a\n"
        "    End\n"
        "eNd."
    )
    assert run_source(source) == {"X": 3, "_a": 1, "x": 3}


def test_example_7_undefined_variable(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    file_path = tmp_path / "input.txt"
    file_path.write_text("BEGIN\n    x := y + 1\nEND.", encoding="utf-8")
    exit_code = main([str(file_path)])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    assert captured.err.strip() == f"{file_path}:2:10: runtime: undefined variable 'y'"


def test_example_8_division_by_zero(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    file_path = tmp_path / "input.txt"
    file_path.write_text("BEGIN\n    x := 1 / 0\nEND.", encoding="utf-8")
    exit_code = main([str(file_path)])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    assert captured.err.strip() == f"{file_path}:2:12: runtime: division by zero"


def test_division_by_float_zero():
    with pytest.raises(PascalError) as exc_info:
        run_source("BEGIN x := 1.0 / 0.0 END.")
    assert exc_info.value.category == "runtime"
    assert exc_info.value.message == "division by zero"


def test_example_9_missing_semicolon(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    file_path = tmp_path / "input.txt"
    file_path.write_text("BEGIN\n    x := 1\n    y := 2\nEND.", encoding="utf-8")
    exit_code = main([str(file_path)])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    assert captured.err.strip() == f"{file_path}:3:5: syntax: expected ';'"


def test_lexer_number_dot_rules():
    tokens_dot_before = Lexer(".5").tokenize()
    assert [t.kind for t in tokens_dot_before] == ["DOT", "NUMBER", "EOF"]
    tokens_dot_after = Lexer("5.").tokenize()
    assert [t.kind for t in tokens_dot_after] == ["NUMBER", "DOT", "EOF"]
    assert tokens_dot_after[0].value == 5


def test_lexer_whitespace_and_crlf():
    tokens = Lexer("BEGIN\r\n\t x := 12.75\nEND.").tokenize()
    assert [t.kind for t in tokens] == [
        "BEGIN",
        "ID",
        "ASSIGN",
        "NUMBER",
        "END",
        "DOT",
        "EOF",
    ]
    assert tokens[3].value == 12.75


def test_lexer_invalid_colon():
    with pytest.raises(PascalError) as exc_info:
        Lexer("BEGIN x : 1 END.").tokenize()
    assert exc_info.value.category == "lexical"
    assert exc_info.value.line == 1
    assert exc_info.value.column == 9


def test_lexer_invalid_character():
    with pytest.raises(PascalError) as exc_info:
        Lexer("BEGIN @ END.").tokenize()
    assert exc_info.value.category == "lexical"
    assert exc_info.value.line == 1
    assert exc_info.value.column == 7


@pytest.mark.parametrize(
    "source,expected_line,expected_col",
    [
        ("BEGIN END", 1, 10),
        ("BEGIN x := 1", 1, 13),
        ("BEGIN x := 1 END. extra", 1, 19),
        ("BEGIN 123 END.", 1, 7),
        ("", 1, 1),
        ("BEGIN x := ; END.", 1, 12),
        ("BEGIN x := (1 + 2 END.", 1, 19),
        ("BEGIN x :=", 1, 11),
        ("BEGIN x := .5 END.", 1, 12),
        ("BEGIN x := 1e3 END.", 1, 13),
        ("BEGIN x := 1\n", 2, 1),
        ("BEGIN x := 1;", 1, 14),
    ],
)
def test_syntax_errors(source: str, expected_line: int, expected_col: int):
    with pytest.raises(PascalError) as exc_info:
        run_source(source)
    assert exc_info.value.category == "syntax"
    assert exc_info.value.line == expected_line
    assert exc_info.value.column == expected_col


def test_cli_success_and_sorted_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    file_path = tmp_path / "prog.pas"
    file_path.write_text("BEGIN z := 1; a := 2.0 END.", encoding="utf-8")
    exit_code = main([str(file_path)])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    assert captured.out.strip() == '{"a": 2.0, "z": 1}'
    assert json.loads(captured.out) == {"a": 2.0, "z": 1}


def test_cli_missing_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    missing = tmp_path / "nope.pas"
    exit_code = main([str(missing)])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    assert str(missing) in captured.err


def test_cli_wrong_args(capsys: pytest.CaptureFixture[str]):
    exit_code = main([])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "usage:" in captured.err


def test_cli_subprocess(tmp_path: Path):
    file_path = tmp_path / "prog.pas"
    file_path.write_text("BEGIN x := 2 + 3 END.", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "main.py", str(file_path)],
        cwd=Path(__file__).parent,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert proc.stdout.strip() == '{"x": 5}'
    assert proc.stderr == ""
