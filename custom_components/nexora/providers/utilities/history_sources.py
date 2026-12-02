"""On-demand read-only history sources. No durable cache, timers or fake entities.

SGCC uses the exact bounded queries of the verified LUXE v1.1.0 package.
Recorder uses a single SELECT via its configured read-only session (not a
hardcoded SQLite path). Water already reads the supplier entity directly.
"""
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime,timezone
from pathlib import Path
from types import MappingProxyType
import asyncio
import logging
import re
import sqlite3
from time import monotonic
from ...performance import phase,failure

_LOGGER=logging.getLogger(__name__)
SUFFIX=re.compile(r"[0-9]{4,32}\Z")
TABLE=re.compile(r"(?:daily|data)[0-9]{1,64}\Z")
GAS_IDS=MappingProxyType({"crcgas:monthly_gas_usage":"usage","crcgas:monthly_bill_amount":"charge"})
MAX_SCHEMA=4096
DAILY_LIMIT=730
MONTHLY_LIMIT=120
GAS_LIMIT=240

class SourceError(ValueError):
    """A source is missing, ambiguous or incompatible."""

def _freeze_rows(rows):
    return tuple(MappingProxyType(dict(row)) for row in rows)

def _attributes(**parts):
    return MappingProxyType({k:_freeze_rows(v) for k,v in parts.items()})

@dataclass(frozen=True,slots=True)
class HistoryReading:
    role:str
    status:str
    attributes:Mapping
    last_success:datetime|None=None
    direct:bool=True

    def state(self,role):
        return self.status if role==self.role else "unknown"

    def attr(self,role,key):
        if role!=self.role:
            return None
        if key=="last_success":
            return self.last_success.isoformat() if self.last_success else None
        return self.attributes.get(key)

    def available(self,role):
        return role==self.role and self.status=="ready"

def sgcc_file(config_dir):
    """Only the known SGCC file under HA's configured directory is accepted."""
    root=Path(config_dir).resolve(strict=True)
    path=root/"sgcc"/"sgcc_usage.db"
    # Reject symlinks escaping config (including a redirected parent).
    resolved=path.resolve(strict=True)
    if not resolved.is_relative_to(root) or not resolved.is_file():
        raise SourceError("Invalid SGCC source path")
    return resolved

def _table_names(con):
    rows=con.execute("SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE 'daily%' OR name LIKE 'data%') LIMIT ?",(MAX_SCHEMA+1,)).fetchall()
    if len(rows)>MAX_SCHEMA:
        raise SourceError("Too many SGCC tables")
    return [n for (n,) in rows if TABLE.fullmatch(n)]

def _tables(con,suffix):
    return _match_tables(_table_names(con),suffix)

def _match_tables(names,suffix):
    daily=[n for n in names if n.startswith("daily") and n[5:].endswith(suffix) and len(n[5:])>len(suffix)]
    monthly=[n for n in names if n.startswith("data") and n[4:].endswith(suffix) and len(n[4:])>len(suffix)]
    if len(daily)!=1 or len(monthly)!=1 or daily[0][5:]!=monthly[0][4:]:
        raise SourceError("SGCC account table mapping missing or ambiguous")
    return daily[0],monthly[0]

def discover_sgcc_selectors(config_dir):
    """Read only the bounded schema; expose short unambiguous suffixes.

    No account assignment, full account numbers, bill data or file writes.
    A suffix longer than eight digits must be entered manually.
    """
    path=sgcc_file(config_dir)
    deadline=monotonic()+3
    con=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=1)
    try:
        con.set_progress_handler(lambda:int(monotonic()>deadline),1000)
        con.execute("PRAGMA query_only=ON")
        names=_table_names(con)
        # Count all daily/monthly matches, even orphan tables; same strict
        # uniqueness requirements as read_sgcc. Never prefer a paired table
        # if an unmatched table makes the short suffix ambiguous.
        daily={n[5:] for n in names if n.startswith("daily")}
        monthly={n[4:] for n in names if n.startswith("data")}
        counts_d=Counter(v[-n:] for v in daily for n in range(4,min(8,len(v)-1)+1))
        counts_m=Counter(v[-n:] for v in monthly for n in range(4,min(8,len(v)-1)+1))
        selectors=[]
        for value in sorted(daily&monthly):
            for n in range(4,min(8,len(value)-1)+1):
                suffix=value[-n:]
                if counts_d[suffix]==counts_m[suffix]==1:
                    selectors.append(suffix)
                    break
        return tuple(sorted(selectors))
    finally:
        con.close()

def read_sgcc(config_dir,suffix):
    """One consistent transaction. Never create/modify a source DB."""
    if type(suffix) is not str or not SUFFIX.fullmatch(suffix):
        raise SourceError("Invalid SGCC account selector")
    path=sgcc_file(config_dir)
    deadline=monotonic()+3
    con=sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=1)
    try:
        con.set_progress_handler(lambda:int(monotonic()>deadline),1000)
        con.execute("PRAGMA query_only=ON")
        con.execute("BEGIN")
        daily,monthly=_tables(con,suffix)
        # Identifiers originate only from the strictly validated schema.
        # Preserve SQL substring behavior, zero/invalid values, and duplicate
        # periods; the existing history evaluator interprets data quality.
        day=con.execute(f'SELECT date,usage FROM "{daily}" ORDER BY date DESC LIMIT ?', (DAILY_LIMIT,)).fetchall()
        month=con.execute(f"""SELECT substr(name,7),substr(value,1,instr(value,'|')-1),
            substr(substr(value,instr(value,'|')+1),1,instr(substr(value,instr(value,'|')+1),'|')-1)
            FROM "{monthly}" WHERE name GLOB 'month_[0-9][0-9][0-9][0-9]-[0-9][0-9]'
            ORDER BY name DESC LIMIT ?""",(MONTHLY_LIMIT,)).fetchall()
        return _attributes(daily=({"kind":"daily","period":d,"usage":v,"charge":None} for d,v in day),
            monthly=({"kind":"monthly","period":p,"usage":v,"charge":c} for p,v,c in month))
    finally:
        con.close()

def gas_attributes(rows):
    """Original combined limit and UTC month mapping; never sum or dedupe."""
    if len(rows)>GAS_LIMIT:
        raise SourceError("Recorder row bound exceeded")
    result={"usage":[],"charge":[]}
    for sid,ts,value in rows:
        if sid not in GAS_IDS:
            raise SourceError("Unexpected gas statistic")
        if type(ts) not in (int,float):
            raise SourceError("Invalid recorder timestamp")
        try:
            period=datetime.fromtimestamp(ts,timezone.utc).strftime("%Y-%m")
        except (ValueError,OverflowError,OSError):
            raise SourceError("Invalid recorder timestamp") from None
        kind=GAS_IDS[sid]
        result[kind].append({"kind":kind,"period":period,"value":value})
    return _attributes(**result)

def select_gas(session,statistics,metadata):
    """Single bounded SELECT over Recorder's long-term statistics models."""
    from sqlalchemy import select
    stmt=(select(metadata.statistic_id,statistics.start_ts,statistics.state)
        .select_from(statistics).join(metadata,metadata.id==statistics.metadata_id)
        .where(metadata.statistic_id.in_(tuple(GAS_IDS)))
        .order_by(statistics.start_ts.desc()).limit(GAS_LIMIT))
    return gas_attributes(session.execute(stmt).all())

def read_gas(hass):
    # Verified against HA 2026.11.3. Imports are lazy so an installation
    # without Recorder can still query other sources. This is an internal
    # model adapter, not a promise of an indefinitely stable HA API.
    from homeassistant.helpers.recorder import session_scope
    from homeassistant.components.recorder.db_schema import Statistics,StatisticsMeta
    with session_scope(hass=hass,read_only=True) as session:
        return select_gas(session,Statistics,StatisticsMeta)

@dataclass(frozen=True,slots=True)
class SourceConfig:
    """Explicit local source selection, never derived from an utterance.

    Account selectors are local configuration, not public household IDs.
    A partial/fresh install may configure neither, one, or two accounts.
    """
    electricity:tuple=()
    gas:bool=False
    def __post_init__(self):
        if type(self.electricity) is not tuple or len(self.electricity)>2 or type(self.gas) is not bool:
            raise SourceError("Invalid history source configuration")
        accounts={}
        for pair in self.electricity:
            if type(pair) is not tuple or len(pair)!=2:
                raise SourceError("Invalid history source selector")
            prop,suffix=pair
            if prop not in ("j","l") or prop in accounts or type(suffix) is not str or not SUFFIX.fullmatch(suffix):
                raise SourceError("Invalid history source selector")
            if any(suffix.endswith(v) or v.endswith(suffix) for v in accounts.values()):
                raise SourceError("Overlapping SGCC account selectors")
            accounts[prop]=suffix

    def configured(self,role):
        return role=="h.g" and self.gas or role in ("h.j","h.l") and role[2:] in dict(self.electricity)

class HistorySources:
    """Shared source adapter; no cross-request caching or background tasks."""
    def __init__(self,config,sgcc_job,gas_job,clock=None):
        if not isinstance(config,SourceConfig):
            raise SourceError("Invalid source configuration")
        self.config=config
        self._sgcc_job=sgcc_job
        self._gas_job=gas_job
        self._clock=clock or (lambda:datetime.now(timezone.utc))
        # Bound concurrent expensive operations across request sessions.
        self._gate=asyncio.Lock()

    @classmethod
    def from_hass(cls,hass,config):
        async def sgcc(suffix):
            return await hass.async_add_executor_job(read_sgcc,hass.config.config_dir,suffix)
        async def gas():
            from homeassistant.helpers.recorder import get_instance
            return await get_instance(hass).async_add_executor_job(read_gas,hass)
        return cls(config,sgcc,gas)

    def session(self):
        return HistorySession(self)

    def _release(self,task):
        # A cancelled request cannot interrupt an already running executor
        # query. Release the gate only when that read actually finishes.
        self._gate.release()
        if not task.cancelled():
            task.exception()

    async def _run(self,role):
        await self._gate.acquire()
        try:
            task=asyncio.create_task(self._gas_job() if role=="h.g" else self._sgcc_job(dict(self.config.electricity)[role[2:]]))
        except BaseException:
            self._gate.release()
            raise
        task.add_done_callback(self._release)
        return await asyncio.shield(task)

    async def read(self,role):
        if role not in ("h.j","h.l","h.g"):
            raise SourceError("Unknown history role")
        if not self.config.configured(role):
            return HistoryReading(role,"unconfigured",MappingProxyType({}))
        try:
            with phase('history_read'):
                data=await self._run(role)
            required={"usage","charge"} if role=="h.g" else {"daily","monthly"}
            if not isinstance(data,Mapping) or set(data)!=required:
                raise SourceError("Invalid history result")
            limits={"daily":DAILY_LIMIT,"monthly":MONTHLY_LIMIT,"usage":GAS_LIMIT,"charge":GAS_LIMIT}
            if any(not isinstance(v,(list,tuple)) or len(v)>limits[k] for k,v in data.items()):
                raise SourceError("Invalid history row count")
            if role=="h.g" and len(data["usage"])+len(data["charge"])>GAS_LIMIT:
                raise SourceError("Invalid gas combined row count")
            now=self._clock()
            if now.tzinfo is None or now.utcoffset() is None:
                raise SourceError("Aware read timestamp required")
            return HistoryReading(role,"ready",_attributes(**data),now)
        except Exception as err:
            failure('history_error')
            # Never expose private account selectors, paths, SQL or raw errors.
            _LOGGER.warning("Utility history source unavailable: role=%s type=%s",role,type(err).__name__)
            return HistoryReading(role,"error",MappingProxyType({}))

class HistorySession:
    """One query/scene scope, shared for all metrics of an account.

    Destroy after the reply. No TTL, disk writes, or reuse across queries.
    """
    def __init__(self,sources):
        self.sources=sources
        self._results={}
        self._lock=asyncio.Lock()

    async def async_read(self,role):
        async with self._lock:
            if role not in self._results:
                self._results[role]=await self.sources.read(role)
            return self._results[role]
