"""Pure read-only appliance role snapshots and legacy numeric semantics."""
from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from types import MappingProxyType
from collections.abc import Mapping
from ...core.bindings import EntityRef
from ...core.quality import DataQuality, Observation, SourceRef
from ...data_access.entity_reader import EntitySnapshot
from .contract import ROLES

BAD=frozenset(("unknown","unavailable","未知","",None))

def numeric(value):
    """HA state numbers are often strings; bools and nonfinite values are not readings."""
    if type(value) not in (str,int,float):
        return None
    try:
        n=float(value)
        return n if isfinite(n) else None
    except (ValueError,OverflowError):
        return None

def number(value,lo=0,hi=1000000000):
    n=numeric(value)
    return n if n is not None and lo<=n<=hi else None

def unavailable(value):
    return "数据不可用" if value=="unavailable" else "状态未知"

def val(value,unit="",lo=0,hi=1000000000):
    n=number(value,lo,hi)
    return "数据不可用" if n is None else str(round(n,2))+unit

def sw(value,on="已开启",off="已关闭"):
    return on if value=="on" else off if value=="off" else unavailable(value)

def enum(value,choices):
    return choices.get(value,unavailable(value)) if isinstance(value,str) else unavailable(value)

def quality(value):
    if value=="unavailable":
        return DataQuality.UNAVAILABLE
    if value is None or (isinstance(value,str) and value in BAD):
        return DataQuality.UNKNOWN
    return DataQuality.VALID

@dataclass(frozen=True,slots=True)
class RoleSnapshot:
    ref:EntityRef
    snapshot:EntitySnapshot | None

    def __post_init__(self):
        if not isinstance(self.ref,EntityRef):
            raise ValueError("Invalid appliance reference")
        if self.snapshot is not None and (not isinstance(self.snapshot,EntitySnapshot)
                or self.snapshot.ref.identity!=self.ref.identity
                or self.snapshot.ref.attribute!=self.ref.attribute):
            raise ValueError("Mismatched appliance identity")

    def value(self,attribute=None):
        if self.snapshot is None:
            return "unknown" if attribute is None else None
        return self.snapshot.value(attribute)

    def observation(self,target,metric,now,attribute=None):
        v=self.value(attribute)
        q=quality(v)
        if q!=DataQuality.VALID:
            v=None
        elif type(v) not in (str,int,float,bool) or (type(v) is float and not isfinite(v)):
            v,q=None,DataQuality.INVALID
        return Observation(metric,target,v,None,q,
            SourceRef("entity",self.snapshot.ref.entity_id) if self.snapshot else None,
            self.snapshot.last_updated if self.snapshot else None,now)

class Readings:
    """One aligned immutable batch. No service calls or history queries."""
    def __init__(self,roles):
        if not isinstance(roles,Mapping) or not all(isinstance(v,RoleSnapshot) for v in roles.values()):
            raise ValueError("Invalid role snapshots")
        self._roles=MappingProxyType(dict(roles))

    def state(self,role):
        item=self._roles.get(role)
        return item.value() if item is not None else "unknown"

    def attr(self,role,key):
        item=self._roles.get(role)
        return item.value(key) if item is not None else None

    def observation(self,target,role,now,attribute=None):
        metric=role if attribute is None else role+"."+attribute
        item=self._roles.get(role)
        if item is None:
            return Observation(metric,target,None,None,DataQuality.UNKNOWN,read_at=now)
        return item.observation(target,metric,now,attribute)

async def read_roles(reader,device,refs,attributes=frozenset()):
    if device not in ROLES or not isinstance(refs,Mapping) or set(refs)-set(ROLES[device]):
        raise ValueError("Invalid appliance role mapping")
    if not all(isinstance(v,EntityRef) and v.attribute is None for v in refs.values()):
        raise ValueError("Invalid appliance role reference")
    # A single entity may legitimately back several roles. Read it only once.
    unique=tuple(dict.fromkeys(refs.values()))
    selected=getattr(reader,"async_read_selected",None)
    rows=await selected(unique,attributes) if callable(selected) else await reader.async_read_many(unique)
    if type(rows) is not tuple or len(rows)!=len(unique):
        raise ValueError("Misaligned appliance state batch")
    by_ref={ref:RoleSnapshot(ref,row) for ref,row in zip(unique,rows)}
    return Readings({role:by_ref[ref] for role,ref in refs.items()})
