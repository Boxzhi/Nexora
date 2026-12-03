"""Result of an internal read-only query execution."""
from dataclasses import dataclass
from typing import Any

@dataclass(frozen=True)
class ExecutionResult:
    response: Any = None
    error: str | None = None
    presentation: Any = None
