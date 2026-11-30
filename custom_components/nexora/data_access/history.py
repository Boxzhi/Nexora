"""Read-only historical queries. Refresh and supplier I/O are separate concerns."""
from dataclasses import dataclass
from typing import Protocol
from datetime import datetime

from ..core.targets import TargetRef,identifier
from ..core.periods import PeriodSpec,PeriodKind
from ..core.quality import Observation,Coverage,Limitation,QueryStatus,aware


@dataclass(frozen=True, slots=True)
class HistoryRequest:
    source_id: str
    target: TargetRef
    metric: str
    period: PeriodSpec

    def __post_init__(self):
        identifier(self.source_id)
        identifier(self.metric)
        if not isinstance(self.target,TargetRef) or not isinstance(self.period,PeriodSpec):
            raise ValueError("Invalid historical request")
        if self.period.kind not in {PeriodKind.CALENDAR_DAY,PeriodKind.CALENDAR_MONTH,
                PeriodKind.CALENDAR_YEAR,PeriodKind.CUSTOM_RANGE,PeriodKind.BILLING_CYCLE,
                PeriodKind.LATEST_BILL}:
            raise ValueError("Unsupported history period")


@dataclass(frozen=True, slots=True)
class HistoryBatch:
    request: HistoryRequest
    status: QueryStatus
    records: tuple[Observation,...] = ()
    coverage: tuple[Coverage,...] = ()
    limitations: tuple[Limitation,...] = ()
    refreshed_at: datetime | None = None

    def __post_init__(self):
        if not isinstance(self.request,HistoryRequest) or not isinstance(self.status,QueryStatus):
            raise ValueError("Invalid history batch")
        for values,kind in ((self.records,Observation),(self.coverage,Coverage),
                            (self.limitations,Limitation)):
            if type(values) is not tuple or not all(isinstance(x,kind) for x in values):
                raise ValueError("Invalid history records")
        aware(self.refreshed_at)
        for o in self.records:
            if (o.target!=self.request.target or o.metric!=self.request.metric
                    or o.period is None):
                raise ValueError("Historical record scope mismatch")
            requested,actual=self.request.period,o.period
            if requested.start is not None and (actual.start is None
                    or actual.start<requested.start or actual.end>requested.end):
                raise ValueError("Historical record outside requested range")
        for c in self.coverage:
            if c.target!=self.request.target or c.metric!=self.request.metric:
                raise ValueError("Historical coverage scope mismatch")
            requested=self.request.period
            actual=c.period
            if requested.start is not None and actual is not None and (
                    actual.start is None or actual.start<requested.start or actual.end>requested.end):
                raise ValueError("Historical coverage outside requested range")
        if self.status==QueryStatus.COMPLETED and not (self.records or self.coverage or self.limitations):
            raise ValueError("Empty history result needs explicit coverage or limitation")
        if self.status!=QueryStatus.COMPLETED and not self.limitations:
            raise ValueError("Incomplete history result needs a limitation")


class HistoryReader(Protocol):
    async def async_query(self, request: HistoryRequest) -> HistoryBatch: ...
