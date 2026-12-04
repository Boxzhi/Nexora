"""Immutable selected attributes from a single HA read batch."""
from dataclasses import dataclass
from collections.abc import Mapping
from math import isfinite
from types import MappingProxyType
from ...data_access.entity_reader import EntitySnapshot

ATTRS=frozenset(("current_temperature","current_position","hvac_action","event_type","当前位置（事件上报用）","锁动作","工作状态","arrears"))
BAD=("unknown","unavailable","未知","不可用","",None)

def number(v):
    if v is None or isinstance(v,bool):
        return None
    try:
        x=float(v)
        return x if isfinite(x) else None
    except (ValueError,TypeError,OverflowError):
        return None

def valid(v,lo,hi):
    x=number(v)
    return x is not None and lo<=x<=hi

def fmt(v,unit="",lo=0,hi=1000000):
    return f"{float(v):.2f}".rstrip("0").rstrip(".")+unit if valid(v,lo,hi) else "数据不可用"

@dataclass(frozen=True,slots=True)
class Readings:
    rows:Mapping
    def state(self,eid):
        row=self.rows.get(eid)
        return row.state if row is not None else "unknown"
    def attr(self,eid,key):
        row=self.rows.get(eid)
        return row.attributes.get(key) if row is not None else None

async def read(reader,bindings,ids,*,attrs=ATTRS):
    ids=tuple(dict.fromkeys(e for e in ids if e is not None))
    refs=tuple(bindings.refs[e] for e in ids)
    selected=getattr(reader,"async_read_selected",None)
    rows=await selected(refs,attrs) if callable(selected) else await reader.async_read_many(refs)
    if type(rows) is not tuple or len(rows)!=len(refs):
        raise ValueError("Misaligned Home snapshot")
    for ref,row in zip(refs,rows):
        if row is not None and (not isinstance(row,EntitySnapshot) or row.ref.identity!=ref.identity or row.ref.attribute!=ref.attribute):
            raise ValueError("Home snapshot identity mismatch")
    return Readings(MappingProxyType(dict(zip(ids,rows))))
