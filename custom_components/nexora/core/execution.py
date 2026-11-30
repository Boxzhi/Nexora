"""Bounded execution context, without a raw Home Assistant instance."""
from dataclasses import dataclass, field
from datetime import datetime
from math import isfinite
from time import monotonic
from typing import Callable

from .bindings import BindingSnapshot
from .quality import aware
from ..data_access.entity_reader import EntityReader
from ..data_access.history import HistoryReader


class QuerySuperseded(Exception):
    """The originating session or registry is no longer current."""


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    bindings: BindingSnapshot
    # Legacy migration does not use the native readers. Native providers
    # must require their appropriate reader before executing.
    entity_reader: EntityReader | None
    history_reader: HistoryReader | None
    now: datetime  # aware timestamp in the configured HA timezone
    deadline: float
    registry_revision: int
    is_current: Callable[[],bool] = field(repr=False,compare=False)
    clock: Callable[[],float] = field(default=monotonic,repr=False,compare=False)

    def __post_init__(self):
        if not isinstance(self.bindings,BindingSnapshot):
            raise ValueError("Invalid binding snapshot")
        if not isinstance(self.now,datetime):
            raise ValueError("Execution time required")
        aware(self.now)
        if type(self.deadline) not in (int,float) or not isfinite(self.deadline):
            raise ValueError("Invalid deadline")
        if type(self.registry_revision) is not int or self.registry_revision<0:
            raise ValueError("Invalid registry revision")
        if not callable(self.is_current) or not callable(self.clock):
            raise ValueError("Invalid execution guard")

    def remaining_seconds(self):
        return max(0.0,self.deadline-self.clock())

    def checkpoint(self):
        """Cooperative check; an executor must also enforce the async timeout."""
        if not self.is_current():
            raise QuerySuperseded()
        if self.remaining_seconds()<=0:
            raise TimeoutError("Query deadline exceeded")
