import argparse
import sys
from pathlib import Path

from device import SerialDevice
from errors import DeviceError, GlowError, SemanticError
from interpreter import ExecutionResult, Interpreter
from lexer import Lexer
from parser import Parser
from semantic import SemanticAnalyzer


def run_source(source: str, device: object | None = None) -> ExecutionResult:
    program = Parser(Lexer(source)).parse()
    SemanticAnalyzer().check(program)
    return Interpreter(device=device).interpret(program)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="main.py")
    parser.add_argument("path")
    parser.add_argument("-p", "--port", default=None)
    parser.add_argument("--baudrate", type=int, default=115200)
    parser.add_argument("--frames", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    arg_parser = build_arg_parser()
    try:
        args = arg_parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 1

    filepath = args.path
    try:
        source = Path(filepath).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"{filepath}: io: {exc}", file=sys.stderr)
        return 1

    try:
        program = Parser(Lexer(source)).parse()
        SemanticAnalyzer().check(program)
        if args.port:
            with SerialDevice(args.port, baudrate=args.baudrate) as device:
                result = Interpreter(device=device).interpret(program)
        else:
            result = Interpreter().interpret(program)
    except GlowError as exc:
        print(exc.format(filepath), file=sys.stderr)
        return 1
    except SemanticError as exc:
        print(exc.format(), file=sys.stderr)
        return 1
    except DeviceError as exc:
        print(f"{filepath}: device: {exc}", file=sys.stderr)
        return 1

    for entry in result.trace:
        print(entry.format())
    print(f"Total time: {result.total_time_ms}ms")

    if args.frames:
        for frame in result.frames:
            print(frame)

    return 0


if __name__ == "__main__":
    sys.exit(main())
