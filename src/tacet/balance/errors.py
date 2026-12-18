"""Balance errors: always name the domain, key path, file and line (BALANCE_CONFIG §2)."""

from collections.abc import Sequence


def format_path(path: Sequence[str | int]) -> str:
    out = ""
    for part in path:
        out += f"[{part}]" if isinstance(part, int) else (f".{part}" if out else part)
    return out


class BalanceError(Exception):
    def __init__(
        self,
        domain: str,
        path: Sequence[str | int],
        message: str,
        file: str = "",
        line: int = 0,
        suggestions: Sequence[str] = (),
    ) -> None:
        self.domain = domain
        self.path = tuple(path)
        self.message = message
        self.file = file
        self.line = line
        self.suggestions = tuple(suggestions)
        super().__init__(str(self))

    def __str__(self) -> str:
        where = self.file + (f":{self.line}" if self.line else "")
        key = format_path((self.domain, *self.path))
        text = f"{where}: {key}: {self.message}" if where else f"{key}: {self.message}"
        if self.suggestions:
            text += " (did you mean " + " or ".join(f"`{s}`" for s in self.suggestions) + "?)"
        return text
