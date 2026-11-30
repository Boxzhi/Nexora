"""Immutable query requests and bounded plans, independent of routing and HA."""
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite

from .targets import TargetRef, identifier
from .periods import PeriodSpec


def parameters(value):
    """Canonical, hashable parameters; reject duplicate names or mutable values."""
    if type(value) is not tuple or len(value) > 32:
        raise ValueError("Invalid query parameters")
    keys = set()
    for pair in value:
        if type(pair) is not tuple or len(pair) != 2:
            raise ValueError("Invalid query parameter")
        key, item = pair
        identifier(key)
        if key in keys or type(item) not in (str, int):
            raise ValueError("Duplicate or invalid query parameter")
        if type(item) is str and len(item) > 1024:
            raise ValueError("Query parameter too long")
        keys.add(key)
    return tuple(sorted(value))


@dataclass(frozen=True, slots=True)
class QueryRequest:
    family: str
    target: TargetRef
    metric: str | None = None
    period: PeriodSpec | None = None
    goal: str | None = None
    parameters: tuple = ()

    def __post_init__(self):
        identifier(self.family)
        if not isinstance(self.target, TargetRef):
            raise ValueError("Invalid target")
        if (self.metric is None) == (self.goal is None):
            raise ValueError("Specify exactly one metric or goal")
        identifier(self.metric if self.metric is not None else self.goal)
        if self.period is not None and not isinstance(self.period, PeriodSpec):
            raise ValueError("Invalid period")
        object.__setattr__(self, "parameters", parameters(self.parameters))


@dataclass(frozen=True, slots=True)
class QueryStep:
    id: str
    capability_id: str
    provider_id: str
    request: QueryRequest

    def __post_init__(self):
        for value in (self.id, self.capability_id, self.provider_id):
            identifier(value)
        if not isinstance(self.request, QueryRequest) or self.request.metric is None:
            raise ValueError("Execution requires a resolved metric")


class StopKind(StrEnum):
    NO_LIGHTS_ON = "no_lights_on"
    DEVICE_OFF = "device_off"
    ALL_DEVICES_OFF = "all_devices_off"
    CYCLE_NOT_RUNNING = "cycle_not_running"


@dataclass(frozen=True, slots=True)
class StopCondition:
    kind: StopKind
    trigger_step_id: str
    skip_step_ids: tuple[str, ...]

    def __post_init__(self):
        if not isinstance(self.kind, StopKind):
            raise ValueError("Invalid stop kind")
        identifier(self.trigger_step_id)
        if type(self.skip_step_ids) is not tuple or not self.skip_step_ids:
            raise ValueError("Stop condition requires explicit supplements")
        for value in self.skip_step_ids:
            identifier(value)
        if len(set(self.skip_step_ids)) != len(self.skip_step_ids):
            raise ValueError("Duplicate skip step")


@dataclass(frozen=True, slots=True)
class QueryPlan:
    primary: tuple[QueryStep, ...]
    supplements: tuple[QueryStep, ...] = ()
    stop_conditions: tuple[StopCondition, ...] = ()
    scene_id: str | None = None
    timeout: float = 12.0
    registry_revision: int = 0

    def __post_init__(self):
        if any(type(x) is not tuple for x in (self.primary, self.supplements, self.stop_conditions)):
            raise ValueError("Immutable tuples required")
        if self.scene_id is not None:
            identifier(self.scene_id)
        members = self.primary + self.supplements
        if not self.primary or len(members) > (12 if self.scene_id else 4):
            raise ValueError("Invalid plan size")
        if not all(isinstance(s, QueryStep) for s in members):
            raise ValueError("Invalid plan step")
        if len({s.id for s in members}) != len(members):
            raise ValueError("Duplicate step ID")
        if len({s.request for s in members}) != len(members):
            raise ValueError("Duplicate semantic request")
        if (type(self.timeout) not in (int, float) or not isfinite(self.timeout)
                or not 0 < self.timeout <= 12):
            raise ValueError("Invalid plan timeout")
        if type(self.registry_revision) is not int or self.registry_revision < 0:
            raise ValueError("Invalid registry revision")
        primary_ids = {s.id for s in self.primary}
        supplement_ids = {s.id for s in self.supplements}
        for stop in self.stop_conditions:
            if (not isinstance(stop, StopCondition) or stop.trigger_step_id not in primary_ids
                    or not set(stop.skip_step_ids) <= supplement_ids):
                raise ValueError("Stop rule may only suppress explicit supplements")
