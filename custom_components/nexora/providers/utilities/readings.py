"""Immutable role-aligned state snapshot and finite numeric conversion."""
from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from types import MappingProxyType
from ...data_access.entity_reader import EntitySnapshot

BAD={"","unknown","unavailable","none","null","未知","不可用"}
def valid(v):
    return v is not None and str(v).strip().lower() not in BAD

def number(v,nonnegative=True):
    if type(v) not in (int,float,str):
        return None
    try:
        x=float(v)
        return x if isfinite(x) and (not nonnegative or x>=0) else None
    except (ValueError,OverflowError):
        return None

def fmt(v,kind,unit="",nonnegative=True):
    if kind=="text":
        return str(v) if valid(v) else "数据不可用"
    x=number(v,nonnegative)
    if x is None:
        return "数据不可用"
    return (f"{x:.2f}" if kind=="money" else f"{x:.3f}".rstrip("0").rstrip("."))+unit

def parse_stamp(v):
    if isinstance(v,datetime):
        return v
    if not valid(v):
        return None
    try:
        return datetime.fromisoformat(str(v).replace(", "," ").replace("Z","+00:00"))
    except (ValueError,OverflowError):
        return None

def stamp(v,now):
    d=parse_stamp(v)
    if d is None:
        return "数据不可用"
    return (d.astimezone(now.tzinfo) if d.tzinfo else d).strftime("%Y-%m-%d %H:%M:%S")

def balance_stamp(r,role,now):
    """Prefer a supplier-confirmed collection timestamp, never HA write time."""
    fetched=parse_stamp(r.safe_attr(role,"last_fetched_at"))
    if fetched is not None and fetched.utcoffset() is not None and fetched<=now:
        return stamp(fetched,now)
    return stamp(r.safe_attr(role,"last_reset"),now)

def debt(v,negative_balance=False):
    x=number(v,False)
    if x is None:
        return "欠费情况暂无法确认"
    if (x<0 if negative_balance else x>0):
        return "欠费"+fmt(abs(x),"money","元")
    return "当前无欠费"+("（按余额判断）" if negative_balance else "")

@dataclass(frozen=True,slots=True)
class Readings:
    rows: object
    def state(self,role):
        row=self.rows.get(role)
        return row.state if row is not None else "unknown"
    def attr(self,role,key):
        row=self.rows.get(role)
        return row.attributes.get(key) if row is not None else None
    def available(self,role):
        return self.state(role) not in ("unknown","unavailable","")
    def safe_attr(self,role,key):
        return self.attr(role,key) if self.available(role) else None

ATTRIBUTES=frozenset(("last_fetched_at","last_reset","arrears","last_successful_fetch","usage","charge","read_date","end_meter","billing_month","recent_bills","last_success","daily","monthly"))

async def read_roles(reader,bindings,roles):
    roles=tuple(dict.fromkeys(roles))
    if getattr(bindings,'partial',False):
        roles=tuple(r for r in roles if r in bindings.refs)
    refs=tuple(bindings.refs[r] for r in roles)
    selected=getattr(reader,"async_read_selected",None)
    rows=await selected(refs,ATTRIBUTES) if callable(selected) else await reader.async_read_many(refs)
    if type(rows) is not tuple or len(rows)!=len(refs):
        raise ValueError("Misaligned utility snapshot")
    for ref,row in zip(refs,rows):
        if row is not None and (not isinstance(row,EntitySnapshot) or row.ref.identity!=ref.identity or row.ref.attribute!=ref.attribute):
            raise ValueError("Utility entity identity mismatch")
    return Readings(MappingProxyType(dict(zip(roles,rows))))
