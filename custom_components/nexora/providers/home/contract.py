"""Exact catalog contracts for the 85 fixed Home capabilities."""
from dataclasses import dataclass
from pathlib import Path
import json
from types import MappingProxyType

@dataclass(frozen=True,slots=True)
class Request:
    query:str
    target:str

def registry():
    rows=json.loads((Path(__file__).parents[2]/"catalogs"/"home.json").read_text(encoding="utf-8"))["capabilities"]
    result={}
    for c in rows:
        if (c.get("intent")!="LuxeHomeQuery" or c.get("read_only") is not True
                or c.get("parameter") or c.get("parameter_slots") or c.get("native_slots")
                or set(c["slots"])!={"luxe_home_query","luxe_home_target"}
                or any(type(v) is not str for v in c["slots"].values())):
            raise ValueError("Invalid Home catalog")
        result[c["id"]]=MappingProxyType({**c,"slots":MappingProxyType(c["slots"])})
    if len(rows)!=85 or len(result)!=85 or len({tuple(c["slots"].values()) for c in result.values()})!=85:
        raise ValueError("Invalid Home capability count")
    return MappingProxyType(result)

def request_for(cap,reply,contracts):
    expected=contracts.get(cap.get("id"))
    if expected is None or reply.capability!=cap.get("id"):
        raise ValueError("Unregistered Home query")
    keys=("intent","read_only","slots","sentence","parameter","parameter_slots","native_slots","parameter_year_offset")
    if any(cap.get(k)!=expected.get(k) for k in keys) or cap.get("read_only") is not True:
        raise ValueError("Home contract mismatch")
    slots=expected["slots"]
    if reply.slots!=slots or reply.sentence!=expected["sentence"]:
        raise ValueError("Home reply mismatch")
    return Request(slots["luxe_home_query"],slots["luxe_home_target"])
