"""Role-aligned bindings for the current utility provider."""
from dataclasses import dataclass
from collections.abc import Mapping

@dataclass(frozen=True,slots=True)
class Bindings:
    labels: Mapping
    refs: Mapping
    electric: Mapping
    gas: Mapping
    partial: bool=False
