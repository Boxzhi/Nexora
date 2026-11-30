"""Exact built-in capabilities; no arbitrary metric, period or entity input."""
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
import json
from types import MappingProxyType

def catalog():
    return json.loads((Path(__file__).parents[2]/"catalogs"/"utility.json").read_text(encoding="utf-8"))["capabilities"]

@dataclass(frozen=True, slots=True)
class Request:
    kind: str
    metric: str
    property: str
    period: str = ""
    year: int = 0
    month: int = 0
    day: int = 0

def request_for(cap, reply, registry, today):
    cid=cap.get("id")
    expected=registry.get(cid)
    if expected is None or reply.capability!=cid:
        raise ValueError("Unknown utility capability")
    keys=("intent","read_only","slots","parameter","parameter_slots","parameter_year_offset","native_slots","sentence")
    if any(cap.get(k)!=expected.get(k) for k in keys):
        raise ValueError("Utility contract mismatch")
    fixed=expected["slots"]
    parameter_slots=expected.get("parameter_slots",{})
    actual=reply.slots
    if set(actual)!=set(fixed)|set(parameter_slots.values()) or any(type(actual[k])!=type(v) or actual[k]!=v for k,v in fixed.items()):
        raise ValueError("Utility slots mismatch")
    params={k:actual[v] for k,v in parameter_slots.items()}
    if any(type(v) is not int for v in params.values()):
        raise ValueError("Invalid utility parameter type")
    per=fixed.get("utility_period","")
    y=params.get("year",today.year-(per=="last_year"))
    mo=params.get("month",0)
    day=params.get("day",0)
    if not 1<=y<=9999 or ("month" in params and not 1<=mo<=12):
        raise ValueError("Invalid utility period")
    if "day" in params:
        date(y,mo,day)
    if per in {"today","yesterday","before"}:
        d=today-timedelta(days={"today":0,"yesterday":1,"before":2}[per])
        y,mo,day=d.year,d.month,d.day
    elif per=="current":
        y,mo=today.year,today.month
    elif per=="previous":
        d=today.replace(day=1)-timedelta(days=1)
        y,mo=d.year,d.month
    return Request(fixed["utility_kind"],fixed["utility_metric"],fixed["luxe_utility_property"],per,y,mo,day)

def registry():
    rows=catalog()
    result={c["id"]:c for c in rows}
    if len(rows)!=136 or len(result)!=136 or any(c.get("intent")!="LuxeUtilityQuery" or c.get("read_only") is not True for c in rows):
        raise ValueError("Invalid utility catalog")
    return MappingProxyType(result)
