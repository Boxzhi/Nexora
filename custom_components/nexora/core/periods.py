"""Explicit civil-date periods; no implicit local machine timezone."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

from .targets import identifier


class PeriodKind(StrEnum):
    CURRENT_STATE = "current_state"
    LATEST_BILL = "latest_bill"
    CALENDAR_DAY = "calendar_day"
    CALENDAR_MONTH = "calendar_month"
    CALENDAR_YEAR = "calendar_year"
    BILLING_CYCLE = "billing_cycle"
    LIFETIME = "lifetime"
    CUSTOM_RANGE = "custom_range"


def next_month(day: date) -> date:
    return date(day.year + (day.month == 12), day.month % 12 + 1, 1)


def local_today(now: datetime, timezone: str) -> date:
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValueError("An aware timestamp is required")
    return now.astimezone(ZoneInfo(timezone)).date()


@dataclass(frozen=True, slots=True)
class PeriodSpec:
    """Civil dates: start inclusive, end exclusive. Not a data completeness claim."""
    kind: PeriodKind
    start: date | None = None
    end: date | None = None
    cycle_id: str | None = None

    def __post_init__(self):
        if not isinstance(self.kind, PeriodKind):
            raise ValueError("Invalid period kind")
        if (self.start is None) != (self.end is None):
            raise ValueError("Incomplete date range")
        if self.start is not None and (
                type(self.start) is not date or type(self.end) is not date
                or self.start >= self.end):
            raise ValueError("Invalid date range")
        if self.kind == PeriodKind.BILLING_CYCLE:
            identifier(self.cycle_id)
            return
        if self.cycle_id is not None:
            raise ValueError("Unexpected billing cycle")
        if self.kind in {PeriodKind.CURRENT_STATE, PeriodKind.LATEST_BILL, PeriodKind.LIFETIME}:
            if self.start is not None:
                raise ValueError("Unexpected dates")
            return
        if self.start is None:
            raise ValueError("Dates required")
        try:
            if self.kind == PeriodKind.CALENDAR_DAY and self.end != self.start + timedelta(days=1):
                raise ValueError("Not a calendar day")
            if self.kind == PeriodKind.CALENDAR_MONTH and (
                    self.start.day != 1 or self.end != next_month(self.start)):
                raise ValueError("Not a calendar month")
            if self.kind == PeriodKind.CALENDAR_YEAR and (
                    (self.start.month, self.start.day) != (1, 1)
                    or self.end != date(self.start.year + 1, 1, 1)):
                raise ValueError("Not a calendar year")
        except OverflowError as err:
            raise ValueError("Date outside supported range") from err

    @classmethod
    def day(cls, value: date):
        return cls(PeriodKind.CALENDAR_DAY, value, value + timedelta(days=1))

    @classmethod
    def month(cls, year: int, month: int):
        start = date(year, month, 1)
        return cls(PeriodKind.CALENDAR_MONTH, start, next_month(start))

    @classmethod
    def year(cls, year: int):
        return cls(PeriodKind.CALENDAR_YEAR, date(year, 1, 1), date(year + 1, 1, 1))
