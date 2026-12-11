from errors import PascalError
from parser import Assign, BinOp, Block, Empty, Num, Program, UnaryOp, Var, Print


class Interpreter:
    def __init__(self) -> None:
        self.scopes: list[dict[str, int | float]] = [] # как стек 

    def _find_scope(self, name: str) -> dict[str, int | float] | None:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope
        return None

    def _eval(self, node: object) -> int | float | None:
        match node:
            case Print(expr):
                val = self._eval(expr)
                print(val)

                return None
            case Program(block):
                return self._run_block(block)
            case Block():
                self._run_block(node)
                return None 
            case Assign(name, expr):
                value = self._eval(expr)
                target = self._find_scope(name)
                if target is None:
                    target = self.scopes[-1]
                target[name] = value
                return None
            case BinOp(left, op, right):
                a = self._eval(left)
                b = self._eval(right)
                match op.value:
                    case "MOD":
                        if b == 0:
                            raise PascalError("runtime", "division by zero", op.line, op.column)
                        return a % b 
                    case "+":
                        return a + b
                    case "-":
                        return a - b
                    case "*":
                        return a * b
                    case "/":
                        if b == 0:
                            raise PascalError("runtime", "division by zero", op.line, op.column)
                        return a / b
            case UnaryOp(op, expr):
                val = self._eval(expr)
                return -val if op.value == "-" else +val
            case Num(value):  
                return value
            case Var(token): 
                name = str(token.value)
                scope = self._find_scope(name)
                if scope is None:
                    raise PascalError(
                        "runtime",
                        f"undefined variable '{name}'",
                        token.line,
                        token.column,
                    )
                return scope[name]
            case Empty():
                return None

    def _run_block(self, block: Block) -> dict[str, int | float]:
        local_scope: dict[str, int | float] = {}
        self.scopes.append(local_scope)
        try:
            for stmt in block.statements:
                self._eval(stmt)
            return local_scope
        finally:
            self.scopes.pop()

    def interpret(self, tree: Program) -> dict[str, int | float]:
        self.scopes = []
        root_scope = self._eval(tree)
        return dict(sorted(root_scope.items()))
