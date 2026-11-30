"""Declarative provider boundary; no implicit registration or HA calls."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol, TYPE_CHECKING

from .targets import TargetRef, identifier
from .periods import PeriodKind
from .models import QueryRequest
from .quality import QueryResult
from .bindings import BindingSnapshot

if TYPE_CHECKING:
    from .execution import ExecutionContext


class ParameterKind(StrEnum):
    INTEGER = "integer"
    TEXT = "text"


@dataclass(frozen=True, slots=True)
class ParameterSpec:
    name: str
    kind: ParameterKind
    required: bool = True

    def __post_init__(self):
        identifier(self.name)
        if not isinstance(self.kind, ParameterKind) or type(self.required) is not bool:
            raise ValueError("Invalid parameter spec")

    def accepts(self, value):
        return type(value) is (int if self.kind == ParameterKind.INTEGER else str)


@dataclass(frozen=True, slots=True)
class CapabilitySpec:
    id: str
    provider_id: str
    family: str
    target: TargetRef
    metric: str
    dimension: str
    periods: tuple[PeriodKind | None, ...] = (None,)
    parameters: tuple[ParameterSpec, ...] = ()

    def __post_init__(self):
        for v in (self.id, self.provider_id, self.family, self.metric, self.dimension):
            identifier(v)
        if not isinstance(self.target, TargetRef):
            raise ValueError("Invalid capability target")
        if (type(self.periods) is not tuple or not self.periods
                or not all(p is None or isinstance(p, PeriodKind) for p in self.periods)
                or len(set(self.periods)) != len(self.periods)):
            raise ValueError("Invalid capability periods")
        if (type(self.parameters) is not tuple
                or not all(isinstance(p, ParameterSpec) for p in self.parameters)
                or len({p.name for p in self.parameters}) != len(self.parameters)):
            raise ValueError("Invalid capability parameters")

    @property
    def meaning(self):
        return self.family, self.target, self.metric

    def accepts(self, request: QueryRequest) -> bool:
        if (request.family, request.target, request.metric) != self.meaning:
            return False
        if (request.period.kind if request.period else None) not in self.periods:
            return False
        rules = {p.name:p for p in self.parameters}
        values = dict(request.parameters)
        return (all(not p.required or p.name in values for p in self.parameters)
                and all(k in rules and rules[k].accepts(v) for k,v in values.items()))


class QueryProvider(Protocol):
    @property
    def provider_id(self) -> str: ...
    async def async_setup(self) -> None: ...
    async def async_capabilities(self, bindings: BindingSnapshot) -> tuple[CapabilitySpec, ...]: ...
    async def async_query(self, request: QueryRequest, context: ExecutionContext) -> QueryResult: ...
    async def async_unload(self) -> None: ...
