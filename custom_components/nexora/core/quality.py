"""Typed observations; execution status is distinct from measurement quality."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from math import isfinite

from .targets import TargetRef, identifier
from .periods import PeriodSpec
from .models import QueryRequest


class QueryStatus(StrEnum):
    COMPLETED = "completed"
    UNSUPPORTED = "unsupported"
    NOT_CONFIGURED = "not_configured"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    ERROR = "error"


class DataQuality(StrEnum):
    VALID = "valid"
    PARTIAL = "partial"
    STALE = "stale"
    UNAVAILABLE = "unavailable"
    UNKNOWN = "unknown"
    STATE_LIMITED = "state_limited"
    CAPABILITY_LIMITED = "capability_limited"
    INVALID = "invalid"
    CONFLICT = "conflict"
    UNSTRUCTURED = "unstructured"


def aware(value):
    if value is not None and (not isinstance(value, datetime) or value.utcoffset() is None):
        raise ValueError("Timestamp must be timezone-aware")


def valid_scalar(value):
    if type(value) in (bool, int):
        return True
    if type(value) is str:
        return len(value) <= 4096
    if type(value) is float:
        return isfinite(value)
    if type(value) is Decimal:
        return value.is_finite()
    if isinstance(value, (TargetRef, datetime)):
        if isinstance(value, datetime):
            aware(value)
        return True
    return False


@dataclass(frozen=True, slots=True)
class SourceRef:
    kind: str
    id: str

    def __post_init__(self):
        identifier(self.kind)
        identifier(self.id)


@dataclass(frozen=True, slots=True)
class Limitation:
    code: str
    target: TargetRef | None = None
    metric: str | None = None

    def __post_init__(self):
        identifier(self.code)
        if self.target is not None and not isinstance(self.target, TargetRef):
            raise ValueError("Invalid limitation target")
        if self.metric is not None:
            identifier(self.metric)


@dataclass(frozen=True, slots=True)
class Observation:
    metric: str
    target: TargetRef
    value: object
    unit: str | None
    quality: DataQuality
    source: SourceRef | None = None
    observed_at: datetime | None = None
    read_at: datetime | None = None
    period: PeriodSpec | None = None

    def __post_init__(self):
        identifier(self.metric)
        if not isinstance(self.target, TargetRef) or not isinstance(self.quality, DataQuality):
            raise ValueError("Invalid observation")
        if self.unit is not None:
            identifier(self.unit)
        if self.source is not None and not isinstance(self.source, SourceRef):
            raise ValueError("Invalid source")
        if self.period is not None and not isinstance(self.period, PeriodSpec):
            raise ValueError("Invalid observation period")
        aware(self.observed_at)
        aware(self.read_at)
        if self.value is not None:
            if self.quality in {DataQuality.UNKNOWN, DataQuality.UNAVAILABLE, DataQuality.INVALID,
                                DataQuality.CAPABILITY_LIMITED, DataQuality.UNSTRUCTURED}:
                raise ValueError("Quality does not authorize a value")
            if not (valid_scalar(self.value) or (type(self.value) is tuple
                    and len(self.value) <= 1000 and all(valid_scalar(v) for v in self.value))):
                raise ValueError("Invalid observation value")
        elif self.quality in {DataQuality.VALID, DataQuality.PARTIAL, DataQuality.STALE}:
            raise ValueError("Value required for this quality")
        if self.unit == "CNY" and self.value is not None and type(self.value) is not Decimal:
            raise ValueError("CNY values require Decimal")


@dataclass(frozen=True, slots=True)
class Coverage:
    metric: str
    target: TargetRef
    valid: int
    expected: int | None = None
    missing: tuple[str, ...] = ()
    period: PeriodSpec | None = None

    def __post_init__(self):
        identifier(self.metric)
        if not isinstance(self.target, TargetRef) or type(self.valid) is not int or self.valid < 0:
            raise ValueError("Invalid coverage")
        if self.expected is not None and (type(self.expected) is not int or self.expected < self.valid):
            raise ValueError("Invalid expected coverage")
        if type(self.missing) is not tuple:
            raise ValueError("Invalid missing coverage")
        for item in self.missing:
            identifier(item)
        if len(set(self.missing)) != len(self.missing):
            raise ValueError("Duplicate missing coverage")
        if self.expected is not None and len(self.missing) > self.expected-self.valid:
            raise ValueError("Inconsistent missing coverage")
        if self.period is not None and not isinstance(self.period, PeriodSpec):
            raise ValueError("Invalid coverage period")


@dataclass(frozen=True, slots=True)
class QueryResult:
    request: QueryRequest
    status: QueryStatus
    observations: tuple[Observation, ...] = ()
    coverage: tuple[Coverage, ...] = ()
    limitations: tuple[Limitation, ...] = ()
    legacy_text: str | None = None

    def __post_init__(self):
        if not isinstance(self.request, QueryRequest) or self.request.metric is None:
            raise ValueError("Invalid result request")
        if not isinstance(self.status, QueryStatus):
            raise ValueError("Invalid execution status")
        for values, item_type in ((self.observations,Observation),(self.coverage,Coverage),
                                  (self.limitations,Limitation)):
            if type(values) is not tuple or not all(isinstance(x,item_type) for x in values):
                raise ValueError("Invalid result members")
        if self.legacy_text is not None and (type(self.legacy_text) is not str
                or not self.legacy_text.strip() or len(self.legacy_text)>65536):
            raise ValueError("Invalid legacy reply")
        if self.legacy_text is not None and self.observations:
            raise ValueError("Unstructured legacy replies cannot claim typed observations")
        if self.status == QueryStatus.COMPLETED:
            if not (self.observations or self.limitations or self.legacy_text):
                raise ValueError("Empty successful result")
        elif not self.limitations:
            raise ValueError("Incomplete execution requires a limitation")


def quality_tags(result: QueryResult) -> frozenset[str]:
    """Non-exclusive facts; presentation may choose a primary summary label."""
    tags = {o.quality.value for o in result.observations}
    if result.legacy_text is not None:
        tags.add(DataQuality.UNSTRUCTURED.value)
    if any(c.expected is not None and c.valid < c.expected or c.missing for c in result.coverage):
        tags.add(DataQuality.PARTIAL.value)
    if DataQuality.VALID.value in tags and DataQuality.STATE_LIMITED.value in tags:
        tags.add("partial_state_limit")
    return frozenset(tags)
