"""Compare legacy cache snapshots with direct history without saving records.

Reports contain only role/status/counts, not account selectors, entity IDs,
dates, values, SQL or source paths. This is evidence for migration review,
never authorization to delete user configuration.
"""
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass,asdict
from decimal import Decimal,InvalidOperation
from datetime import datetime
from .history import date_key
from .readings import parse_stamp
from .history_sources import SourceConfig,HistorySources
from ...data_access.ha_reader import HAEntityReader

PARTS={"h.j":("daily","monthly"),"h.l":("daily","monthly"),"h.g":("usage","charge")}
FIELDS={"daily":("usage",),"monthly":("usage","charge"),"usage":("value",),"charge":("value",)}
LIMITS={"daily":730,"monthly":120,"usage":240,"charge":240}

@dataclass(frozen=True,slots=True)
class PartReport:
    part:str
    cache_rows:int
    source_rows:int
    cache_only_rows:int
    source_only_rows:int
    cache_only_periods:int
    source_only_periods:int
    changed_periods:int
    cache_duplicate_periods:int
    source_duplicate_periods:int
    cache_invalid_rows:int
    source_invalid_rows:int

@dataclass(frozen=True,slots=True)
class AuditReport:
    role:str
    status:str
    cache_state:str
    parts:tuple=()

    @property
    def exact(self):
        return self.status=="equal"

    def summary(self):
        return {"role":self.role,"status":self.status,"cache_state":self.cache_state,
                "parts":[asdict(p) for p in self.parts]}

def _value(v):
    # Compare numeric strings and numbers without rounding to speech
    # precision, but retain invalid values and distinguish bool/null.
    if type(v) in (str,int,float):
        if len(str(v))>128:
            raise ValueError("Oversized history value")
        try:
            d=Decimal(str(v))
            if d.is_finite():
                return ("number",d),d>=0
        except InvalidOperation:
            pass
    if v is None or type(v) in (bool,str,int,float):
        return ("invalid",type(v).__name__,str(v)),False
    raise ValueError("Unexpected history value")

def _index(raw,part):
    if not isinstance(raw,(tuple,list)) or len(raw)>LIMITS[part]:
        raise ValueError("Invalid history collection")
    periods=Counter()
    by_period={}
    invalid=0
    for row in raw:
        if not isinstance(row,Mapping):
            raise ValueError("Invalid history row")
        period=row.get("period")
        if type(period) is not str or len(period)>32:
            raise ValueError("Invalid history period")
        good=date_key(period,part!="daily") is not None
        values=[]
        for field in FIELDS[part]:
            v,valid=_value(row.get(field))
            values.append(v)
            good=good and field in row and valid
        if not good:
            invalid+=1
        periods[period]+=1
        by_period.setdefault(period,Counter())[tuple(values)]+=1
    return periods,by_period,invalid

def _part(part,old,new):
    a,av,ai=_index(old,part)
    b,bv,bi=_index(new,part)
    common=a.keys()&b.keys()
    return PartReport(part,sum(a.values()),sum(b.values()),
        sum((a-b).values()),sum((b-a).values()),
        len(a.keys()-b.keys()),len(b.keys()-a.keys()),
        sum(av[k]!=bv[k] for k in common),
        sum(n>1 for n in a.values()),sum(n>1 for n in b.values()),ai,bi)

def _cache_key(snapshot,role):
    if snapshot is None:
        return None
    if snapshot.state not in ("ready","stale"):
        return (snapshot.state,)
    if parse_stamp(snapshot.attributes.get("last_success")) is None:
        return ("unverified_timestamp",)
    return (snapshot.state,snapshot.attributes.get("last_success"),
            tuple(_index(snapshot.attributes.get(part),part) for part in PARTS[role]))

def compare(role,old,direct,*,after=None,check_stability=False):
    if role not in PARTS or direct.role!=role:
        raise ValueError("Invalid audit role")
    state=old.state if old is not None and old.state in ("ready","stale","error","unknown","unavailable") else "missing"
    if direct.status!="ready":
        return AuditReport(role,"source_"+direct.status,state)
    if old is None or state not in ("ready","stale") or parse_stamp(old.attributes.get("last_success")) is None:
        return AuditReport(role,"cache_unavailable",state)
    try:
        if check_stability and _cache_key(old,role)!=_cache_key(after,role):
            return AuditReport(role,"cache_changed_during_read",state)
        if role=="h.g" and sum(len(old.attributes[k]) for k in PARTS[role])>240:
            raise ValueError("Legacy gas bound exceeded")
        parts=tuple(_part(part,old.attributes.get(part),direct.attr(role,part)) for part in PARTS[role])
    except (ValueError,TypeError,KeyError,OverflowError):
        return AuditReport(role,"invalid_snapshot",state)
    if any(p.cache_only_rows for p in parts):
        status="cache_only_records"
    elif any(p.changed_periods for p in parts):
        status="changed_records"
    elif any(p.source_only_rows for p in parts):
        status="source_extended"
    elif any(p.cache_invalid_rows or p.source_invalid_rows for p in parts):
        status="equal_with_invalid_rows"
    elif any(p.cache_duplicate_periods or p.source_duplicate_periods for p in parts):
        status="equal_with_duplicates"
    elif not all(p.source_rows for p in parts):
        status="empty_or_partial"
    else:
        status="equal"
    return AuditReport(role,status,state,parts)

def inspect_direct(role,direct,cache_state):
    """Source health only: never assert parity with a missing cache."""
    if role not in PARTS or direct.role!=role:
        raise ValueError("Invalid audit role")
    if direct.status!="ready":
        return AuditReport(role,"source_"+direct.status,cache_state)
    try:
        parts=tuple(_part(part,(),direct.attr(role,part)) for part in PARTS[role])
    except (ValueError,TypeError,KeyError,OverflowError):
        return AuditReport(role,"source_invalid",cache_state)
    status=("source_invalid" if any(p.source_invalid_rows for p in parts) else
            "source_duplicates" if any(p.source_duplicate_periods for p in parts) else
            "source_empty_or_partial" if not all(p.source_rows for p in parts) else
            "source_ready")
    return AuditReport(role,status,cache_state,parts)

async def audit_sources(config,sources,reader,cache_refs,*,allow_direct=False):
    """Before/after legacy snapshot check; no refresh service or source writes."""
    session=sources.session()
    out=[]
    for role in PARTS:
        if not config.configured(role):
            continue
        ref=cache_refs.get(role)
        before=await reader.async_read(ref) if ref else None
        direct=await session.async_read(role)
        after=await reader.async_read(ref) if ref else None
        report=compare(role,before,direct,after=after,check_stability=True)
        if allow_direct and report.status=="cache_unavailable" and report.cache_state in ("missing","unknown","unavailable","error"):
            before_state=before.state if before is not None else None
            after_state=after.state if after is not None else None
            if before_state==after_state:
                report=inspect_direct(role,direct,report.cache_state)
            else:
                report=AuditReport(role,"cache_changed_during_read",report.cache_state)
        out.append(report)
    return tuple(out)

def config_from_options(options):
    pairs=tuple((role,options[key]) for role,key in (("j","history_sgcc_primary"),("l","history_sgcc_secondary"))
                if options.get(key,"")!="")
    return SourceConfig(pairs,options.get("history_crcgas",False))

def source_defaults(view,options):
    """Suggest from reviewed electricity bindings or verified legacy mappings, never names alone."""
    from ...core.bindings import BindingOrigin,BindingDisposition
    from ...discovery.provider_roles import GROUPS
    import re
    out=dict(options)
    for role,key in (("j","history_sgcc_primary"),("l","history_sgcc_secondary")):
        if key in out:
            continue
        saved=view.snapshot.get(GROUPS["utility.e."+role].target)
        if saved is not None:
            candidates=[saved] if saved.disposition==BindingDisposition.ACTIVE and saved.origin in (
                BindingOrigin.MANUAL,BindingOrigin.CONFIRMED) else []
        else:
            candidates=[b for b in view.preview.proposals if b.origin==BindingOrigin.LEGACY
                        and b.target.id=="native:utility.e."+role]
        if len(candidates)!=1:
            continue
        rows=[e.entity_id for r in candidates[0].roles if r.role=="balance" for e in r.entities]
        match=re.fullmatch(r"sensor\.electricity_charge_balance_([0-9]{4,16})",rows[0]) if len(rows)==1 else None
        if match:
            out[key]=match.group(1)
    return out

def legacy_cache_refs(view):
    from ...core.bindings import BindingOrigin,BindingDisposition
    from ...discovery.provider_roles import GROUPS
    result={}
    for role,cid in (("h.j","utility.e.j"),("h.l","utility.e.l"),("h.g","utility.g")):
        saved=view.snapshot.get(GROUPS[cid].target)
        if saved is not None:
            candidates=[saved] if saved.disposition==BindingDisposition.ACTIVE else []
        else:
            candidates=[b for b in view.preview.proposals if b.origin==BindingOrigin.LEGACY and b.target==GROUPS[cid].target]
        if len(candidates)!=1:
            continue
        refs=[e for r in candidates[0].roles if r.role=="history" for e in r.entities]
        if len(refs)==1:
            result[role]=refs[0]
    return result

async def async_preview(hass,view,config,*,allow_direct=False):
    import asyncio
    sources=HistorySources.from_hass(hass,config)
    async with asyncio.timeout(15):
        return await audit_sources(config,sources,HAEntityReader.from_hass(hass),legacy_cache_refs(view),allow_direct=allow_direct)
