"""Read-only current history source health verification; count-only reports."""
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal,InvalidOperation
from .history import date_key
from .history_sources import SourceConfig,HistorySources

PARTS={"h.j":("daily","monthly"),"h.l":("daily","monthly"),"h.g":("usage","charge")}
FIELDS={"daily":("usage",),"monthly":("usage","charge"),"usage":("value",),"charge":("value",)}
LIMITS={"daily":730,"monthly":120,"usage":240,"charge":240}

@dataclass(frozen=True,slots=True)
class PartReport:
    part:str
    source_rows:int
    source_duplicate_periods:int
    source_invalid_rows:int

@dataclass(frozen=True,slots=True)
class AuditReport:
    role:str
    status:str
    parts:tuple=()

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

def inspect_direct(role,direct):
    """Validate current source counts, periods and values."""
    if role not in PARTS or direct.role!=role:
        raise ValueError("Invalid audit role")
    if direct.status!="ready":
        return AuditReport(role,"source_"+direct.status)
    try:
        parts=[]
        for part in PARTS[role]:
            periods,_,invalid=_index(direct.attr(role,part),part)
            parts.append(PartReport(part,sum(periods.values()),
                                    sum(n>1 for n in periods.values()),invalid))
    except (ValueError,TypeError,KeyError,OverflowError):
        return AuditReport(role,"source_invalid")
    status=("source_invalid" if any(p.source_invalid_rows for p in parts) else
            "source_duplicates" if any(p.source_duplicate_periods for p in parts) else
            "source_empty_or_partial" if not all(p.source_rows for p in parts) else
            "source_ready")
    return AuditReport(role,status,tuple(parts))

def config_from_options(options):
    pairs=tuple((role,options[key]) for role,key in (("j","history_sgcc_primary"),("l","history_sgcc_secondary"))
                if options.get(key,"")!="")
    return SourceConfig(pairs,options.get("history_crcgas",False))

def source_defaults(view,options):
    """Suggest only from saved, reviewed electricity bindings, never names alone."""
    from ...core.bindings import BindingOrigin,BindingDisposition
    from ...discovery.provider_roles import GROUPS
    import re
    out=dict(options)
    for role,key in (("j","history_sgcc_primary"),("l","history_sgcc_secondary")):
        if key in out:
            continue
        saved=view.snapshot.get(GROUPS["utility.e."+role].target)
        if saved is None or saved.disposition!=BindingDisposition.ACTIVE or saved.origin not in (
                BindingOrigin.MANUAL,BindingOrigin.CONFIRMED):
            continue
        rows=[e.entity_id for r in saved.roles if r.role=="balance" for e in r.entities]
        match=re.fullmatch(r"sensor\.electricity_charge_balance_([0-9]{4,16})",rows[0]) if len(rows)==1 else None
        if match:
            out[key]=match.group(1)
    return out

async def inspect_sources(config,sources):
    """Read only configured current sources, once per verification session."""
    if sources.config!=config:
        raise ValueError("History configuration mismatch")
    session=sources.session()
    out=[]
    for role in PARTS:
        if config.configured(role):
            direct=await session.async_read(role)
            out.append(inspect_direct(role,direct))
    return tuple(out)

async def async_preview(hass,config):
    import asyncio
    sources=HistorySources.from_hass(hass,config)
    async with asyncio.timeout(15):
        return await inspect_sources(config,sources)
