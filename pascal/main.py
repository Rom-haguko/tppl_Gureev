import json
import sys
from pathlib import Path

from errors import PascalError
from interpreter import Interpreter
from lexer import Lexer
from parser import Parser


def run_source(source: str) -> dict[str, int | float]:
    tree = Parser(Lexer(source)).parse()
    return Interpreter().interpret(tree)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python main.py <path>", file=sys.stderr)
        return 1

    filepath = args[0]
    try:
        source = Path(filepath).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"{filepath}: io: {exc}", file=sys.stderr)
        return 1

    try:
        result = run_source(source)
    except PascalError as exc:
        print(exc.format(filepath), file=sys.stderr)
        return 1

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
