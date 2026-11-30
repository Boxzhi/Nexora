"""Immutable snapshots of HA entity data; no service access in this protocol."""
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import IntEnum
from types import MappingProxyType
from collections.abc import Mapping
from typing import Protocol

from ..core.bindings import EntityRef
from ..core.quality import aware


def freeze(value, depth=0):
    """Copy nested state attributes without retaining mutable input references."""
    if depth > 16:
        raise ValueError("Attribute nesting limit exceeded")
    # HA exposes ColorMode and several other attributes as string/int enums.
    # Preserve primitive values, not enum instances or arbitrary objects.
    if isinstance(value,str):
        return str.__str__(value)
    if isinstance(value,IntEnum):
        return int(value)
    if value is None or type(value) in (bool, int, float, Decimal, date):
        return value
    if type(value) is datetime:
        aware(value)
        return value
    if isinstance(value, Mapping):
        if not all(isinstance(k,str) for k in value):
            raise ValueError("Attribute keys must be strings")
        return MappingProxyType({str.__str__(k):freeze(v,depth+1) for k,v in value.items()})
    # HA template ResultWrapper subclasses list/tuple; copy the contents.
    if isinstance(value,(tuple,list)):
        return tuple(freeze(v,depth+1) for v in value)
    if type(value) in (set,frozenset):
        return frozenset(freeze(v,depth+1) for v in value)
    raise ValueError("Unsupported state attribute type")


@dataclass(frozen=True, slots=True)
class EntitySnapshot:
    ref: EntityRef
    state: str
    attributes: Mapping
    last_changed: datetime | None = None
    last_updated: datetime | None = None
    last_reported: datetime | None = None

    def __post_init__(self):
        if not isinstance(self.ref,EntityRef) or type(self.state) is not str:
            raise ValueError("Invalid entity snapshot")
        if not isinstance(self.attributes,Mapping):
            raise ValueError("Invalid attributes")
        object.__setattr__(self,"attributes",freeze(self.attributes))
        for stamp in (self.last_changed,self.last_updated,self.last_reported):
            aware(stamp)

    @property
    def available(self):
        return self.state not in ("unknown","unavailable","")

    def value(self, attribute=None):
        return self.state if attribute is None else self.attributes.get(attribute)


class EntityReader(Protocol):
    async def async_read(self, ref: EntityRef) -> EntitySnapshot | None: ...
    async def async_read_many(self, refs: tuple[EntityRef,...]) -> tuple[EntitySnapshot | None,...]:
        """Return one aligned result per requested reference, including missing entries."""
        ...
