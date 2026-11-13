import runpy
import sys

import pytest

import main


def test_example():
    assert main.tokenize("x = y * 2 + z * 3") == [
        ("IDENT", "x", 1, 1),
        ("OP", "=", 1, 3),
        ("IDENT", "y", 1, 5),
        ("OP", "*", 1, 7),
        ("INT", "2", 1, 9),
        ("OP", "+", 1, 11),
        ("IDENT", "z", 1, 13),
        ("OP", "*", 1, 15),
        ("INT", "3", 1, 17),
    ]


def test_empty_text():
    assert main.tokenize("") == []


def test_whitespace_only():
    assert main.tokenize(" \t\r\n  ") == []


def test_keywords():
    words = "if else while return for def".split()
    tokens = main.tokenize(" ".join(words))
    assert [(kind, value) for kind, value, _, _ in tokens] == [("KEYWORD", w) for w in words]


def test_identifiers():
    assert main.tokenize("_tmp a1 b_2 c") == [
        ("IDENT", "_tmp", 1, 1),
        ("IDENT", "a1", 1, 6),
        ("IDENT", "b_2", 1, 9),
        ("IDENT", "c", 1, 13),
    ]


def test_keyword_prefix_is_identifier():
    assert main.tokenize("iff forx _if") == [
        ("IDENT", "iff", 1, 1),
        ("IDENT", "forx", 1, 5),
        ("IDENT", "_if", 1, 10),
    ]


def test_numbers():
    assert main.tokenize("0 42 3.14 1. 10.005") == [
        ("INT", "0", 1, 1),
        ("INT", "42", 1, 3),
        ("FLOAT", "3.14", 1, 6),
        ("FLOAT", "1.", 1, 11),
        ("FLOAT", "10.005", 1, 14),
    ]


def test_number_followed_by_letters():
    assert main.tokenize("2x") == [("INT", "2", 1, 1), ("IDENT", "x", 1, 2)]


def test_leading_dot_is_error():
    with pytest.raises(main.LexicalError) as info:
        main.tokenize(".5")
    assert str(info.value) == "unexpected character '.'"
    assert (info.value.line, info.value.column) == (1, 1)


def test_second_dot_is_error():
    with pytest.raises(main.LexicalError) as info:
        main.tokenize("1..2")
    assert (info.value.line, info.value.column) == (1, 3)


def test_strings():
    assert main.tokenize('"hello" "" "a b"') == [
        ("STRING", '"hello"', 1, 1),
        ("STRING", '""', 1, 9),
        ("STRING", '"a b"', 1, 12),
    ]


def test_string_keeps_special_characters():
    assert main.tokenize('"# @ 1.5"') == [("STRING", '"# @ 1.5"', 1, 1)]


@pytest.mark.parametrize("text", ['"abc', '"abc\nx"', '"'])
def test_unterminated_string(text):
    with pytest.raises(main.LexicalError) as info:
        main.tokenize(text)
    assert str(info.value) == "unterminated string literal"
    assert (info.value.line, info.value.column) == (1, 1)


def test_operators():
    assert main.tokenize("+ - * / = < > == <= >=") == [
        ("OP", "+", 1, 1),
        ("OP", "-", 1, 3),
        ("OP", "*", 1, 5),
        ("OP", "/", 1, 7),
        ("OP", "=", 1, 9),
        ("OP", "<", 1, 11),
        ("OP", ">", 1, 13),
        ("OP", "==", 1, 15),
        ("OP", "<=", 1, 18),
        ("OP", ">=", 1, 21),
    ]


def test_operators_without_spaces():
    assert main.tokenize("a==b") == [
        ("IDENT", "a", 1, 1),
        ("OP", "==", 1, 2),
        ("IDENT", "b", 1, 4),
    ]
    assert main.tokenize("===") == [("OP", "==", 1, 1), ("OP", "=", 1, 3)]
    assert main.tokenize("<>") == [("OP", "<", 1, 1), ("OP", ">", 1, 2)]


def test_separators():
    assert main.tokenize("(){} ,;") == [
        ("SEP", "(", 1, 1),
        ("SEP", ")", 1, 2),
        ("SEP", "{", 1, 3),
        ("SEP", "}", 1, 4),
        ("SEP", ",", 1, 6),
        ("SEP", ";", 1, 7),
    ]


def test_comments():
    assert main.tokenize("# only comment") == []
    assert main.tokenize("a#x") == [("IDENT", "a", 1, 1)]
    assert main.tokenize("a # comment\nb") == [("IDENT", "a", 1, 1), ("IDENT", "b", 2, 1)]


def test_positions_on_several_lines():
    text = 'x = 1\n\tif y >= 2.5\n\nreturn "s"'
    assert main.tokenize(text) == [
        ("IDENT", "x", 1, 1),
        ("OP", "=", 1, 3),
        ("INT", "1", 1, 5),
        ("KEYWORD", "if", 2, 2),
        ("IDENT", "y", 2, 5),
        ("OP", ">=", 2, 7),
        ("FLOAT", "2.5", 2, 10),
        ("KEYWORD", "return", 4, 1),
        ("STRING", '"s"', 4, 8),
    ]


def test_windows_newlines():
    assert main.tokenize("a\r\nb") == [("IDENT", "a", 1, 1), ("IDENT", "b", 2, 1)]


def test_unexpected_character():
    with pytest.raises(main.LexicalError) as info:
        main.tokenize("a @ b")
    assert str(info.value) == "unexpected character '@'"
    assert (info.value.line, info.value.column) == (1, 3)


def make_file(tmp_path, monkeypatch, text):
    path = tmp_path / "input.txt"
    path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["main.py", str(path)])
    return path


def test_main_prints_tokens(tmp_path, monkeypatch, capsys):
    make_file(tmp_path, monkeypatch, "x = 2")
    assert main.main() == 0
    assert capsys.readouterr().out == "(IDENT, x, 1:1)\n(OP, =, 1:3)\n(INT, 2, 1:5)\n"


def test_main_empty_file(tmp_path, monkeypatch, capsys):
    make_file(tmp_path, monkeypatch, "")
    assert main.main() == 0
    assert capsys.readouterr().out == ""


def test_main_lexical_error(tmp_path, monkeypatch, capsys):
    path = make_file(tmp_path, monkeypatch, "a @ b")
    assert main.main() == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"{path}:1:3: lexical: unexpected character '@'\n"


def test_main_missing_file(tmp_path, monkeypatch, capsys):
    path = tmp_path / "missing.txt"
    monkeypatch.setattr(sys, "argv", ["main.py", str(path)])
    assert main.main() == 1
    assert capsys.readouterr().err != ""


def test_main_invalid_encoding(tmp_path, monkeypatch, capsys):
    path = tmp_path / "bad.txt"
    path.write_bytes(b"\xff\xfe\x00")
    monkeypatch.setattr(sys, "argv", ["main.py", str(path)])
    assert main.main() == 1
    assert capsys.readouterr().err != ""


@pytest.mark.parametrize("argv", [["main.py"], ["main.py", "a.txt", "b.txt"]])
def test_main_wrong_arguments(monkeypatch, capsys, argv):
    monkeypatch.setattr(sys, "argv", argv)
    assert main.main() == 2
    assert "usage" in capsys.readouterr().err


def test_script_entry_point(tmp_path, monkeypatch, capsys):
    make_file(tmp_path, monkeypatch, "x")
    with pytest.raises(SystemExit) as info:
        runpy.run_path(main.__file__, run_name="__main__")
    assert info.value.code == 0
    assert capsys.readouterr().out == "(IDENT, x, 1:1)\n"