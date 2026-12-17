class GlowError(Exception):
    def __init__(self, category: str, message: str, line: int, column: int) -> None:
        super().__init__(message)
        self.category = category
        self.message = message
        self.line = line
        self.column = column

    def format(self, filename: str) -> str:
        return f"{filename}:{self.line}:{self.column}: {self.category}: {self.message}"


class SemanticError(Exception):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("\n".join(errors))
        self.errors = errors

    def format(self) -> str:
        return "\n".join(self.errors)


class DeviceError(Exception):
    pass
