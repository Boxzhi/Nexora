"""Bounded read-only Recorder adapter and per-runtime Wi-Fi continuity.

No background polling, writes, extra database, or user-supplied entity scope.
All inputs come from the identity-checked family source resolver.
"""
import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime,timezone
from math import isfinite
from types import MappingProxyType

from .presence_history import GAP,KNOWN,Presence,replay
from .presence_sources import Sources

RETENTION=10*86400
MAX_ENTITIES=128
MAX_ROWS=4096
HISTORY_TIMEOUT=2.5

def decode_history(raw,ids,start,end):
    if not isinstance(raw,Mapping) or set(raw)-set(ids):
        raise ValueError("Unexpected Recorder scope")
    out={}
    for eid in ids:
        rows=raw.get(eid,())
        if not isinstance(rows,(tuple,list)) or len(rows)>MAX_ROWS:
            raise ValueError("Invalid Recorder row count")
        clean=[]
        for i,row in enumerate(rows):
            if not isinstance(row,Mapping):
                raise ValueError("Invalid Recorder row")
            state=row.get("s")
            at=row.get("lc",row.get("lu"))
            if not isinstance(state,str) or type(at) not in (int,float) or not isfinite(at) or at>end:
                raise ValueError("Invalid Recorder observation")
            if at<start:
                if i:
                    raise ValueError("Recorder observation outside range")
                at=start
            clean.append((at,state))
        out[eid]=tuple(clean)
    return MappingProxyType(out)

def read_recorder(hass,ids,start,end):
    """HA 2026.11.3 significant-state API, same read-only path as History WS."""
    from homeassistant.components.recorder import history
    if (not ids or len(ids)>MAX_ENTITIES or len(set(ids))!=len(ids)
            or any(not isinstance(e,str) or not e.startswith("device_tracker.") for e in ids)
            or not all(type(t) in (float,int) and isfinite(t) for t in (start,end))
            or not 0<end-start<=RETENTION):
        raise ValueError("Invalid presence history request")
    raw=history.get_significant_states(
        hass,datetime.fromtimestamp(start,timezone.utc),
        datetime.fromtimestamp(end,timezone.utc),list(ids),
        include_start_time_state=True,significant_changes_only=True,
        minimal_response=True,no_attributes=True,compressed_state_format=True)
    return decode_history(raw,ids,start,end)

@dataclass(frozen=True,slots=True)
class MemberPresence:
    configured:bool
    presence:Presence

@dataclass(slots=True)
class _Entry:
    key:tuple
    last:Presence=Presence(GAP)

def _key(source):
    # Include current entity names too: Recorder queries names, not registry IDs.
    return (source.key,tuple(sorted((r.identity,r.entity_id) for r in source.trackers)))

def _usable(p,start):
    return p.state in KNOWN and p.confirmed_until is not None and p.confirmed_until>=start

def _recent(prior,history,start):
    """Never let an older/lagging history result undo a newer observation."""
    if not _usable(prior,start):
        return history if _usable(history,start) else Presence(GAP)
    if not _usable(history,start):
        return prior
    if prior.state!=history.state:
        return history if (history.changed_at is not None and history.changed_at>prior.confirmed_until
                            and history.confirmed_until>=prior.confirmed_until) else prior
    # Same state: preserve a proven transition if the other observation lacks
    # a transition anchor. Do not resurrect an event outside retention.
    at=max((t for t in (prior.changed_at,history.changed_at) if t is not None and t>=start),default=None)
    return Presence(prior.state,at,max(prior.confirmed_until,history.confirmed_until))

class PresenceBackend:
    def __init__(self,job,*,timeout=HISTORY_TIMEOUT):
        self._job=job
        self._timeout=timeout
        self._gate=asyncio.Lock()
        self._entries={}
        self._routers={}
        self._revision=None
        self._closed=False

    @classmethod
    def from_hass(cls,hass):
        async def job(ids,start,end):
            from homeassistant.helpers.recorder import get_instance
            return await get_instance(hass).async_add_executor_job(read_recorder,hass,ids,start,end)
        return cls(job)

    def close(self):
        self._closed=True
        self._entries.clear()
        self._routers.clear()

    def _release(self,task):
        self._gate.release()
        if not task.cancelled():
            task.exception()

    async def _read(self,ids,start,end):
        # An executor task cannot be cancelled at the database. Keep its gate
        # until actual completion, so repeated requests do not pile up work.
        if not ids or self._closed or self._gate.locked():
            return None
        await self._gate.acquire()
        try:
            task=asyncio.create_task(self._job(ids,start,end))
        except BaseException:
            self._gate.release()
            raise
        task.add_done_callback(self._release)
        try:
            async with asyncio.timeout(self._timeout):
                data=await asyncio.shield(task)
            if not isinstance(data,Mapping) or set(data)-set(ids):
                return None
            return data
        except Exception:
            return None

    def _sources(self,reader,members):
        result={}
        for n,refs in members.items():
            try:
                s=reader.family_sources(refs,self._routers.get(n,()))
                if not isinstance(s,Sources):
                    raise ValueError("Invalid presence sources")
            except Exception:
                s=Sources(unresolved=bool(refs),configured=bool(refs))
            self._routers[n]=frozenset(r.identity for r in s.trackers if r.registry_id is not None)
            result[n]=s
        # A Wi-Fi identity cannot independently prove two members' presence.
        counts={}
        for s in result.values():
            for ref in s.trackers:
                counts[ref.identity]=counts.get(ref.identity,0)+1
        for n,s in tuple(result.items()):
            if any(counts[r.identity]>1 for r in s.trackers):
                result[n]=Sources(anchors=s.anchors,unresolved=True,configured=True)
                self._routers.pop(n,None)
        return result

    def _entry(self,n,s):
        key=_key(s)
        e=self._entries.get(n)
        if e is None or e.key!=key:
            e=_Entry(key)
            self._entries[n]=e
        return e

    async def snapshot(self,reader,members,now,revision):
        """All members are resolved from the current binding revision.

        A Recorder await is followed by a fresh dynamic source read; an
        obsolete result may not update a changed binding or live state.
        """
        if self._closed:
            raise ValueError("Presence backend closed")
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("Aware timestamp required")
        end=now.timestamp()
        start=end-RETENTION
        if not isinstance(members,Mapping) or len(members)>4:
            raise ValueError("Invalid family scope")
        if self._revision!=revision:
            self._revision=revision
            self._entries.clear()
            self._routers.clear()
        # Calls use the complete family mapping, even for a single-member query.
        for n in tuple(self._entries):
            if n not in members:
                self._entries.pop(n,None)
                self._routers.pop(n,None)
        before=self._sources(reader,members)
        entries={n:self._entry(n,s) for n,s in before.items()}
        ids=tuple(sorted({r.entity_id for s in before.values() if not s.unresolved
                          for r in s.trackers}))
        data=await self._read(ids,start,end) if len(ids)<=MAX_ENTITIES else None
        if self._closed or self._revision!=revision:
            # The caller will discard a superseded binding revision.
            return MappingProxyType({n:MemberPresence(s.configured,Presence(s.live))
                                      for n,s in before.items()})
        after=self._sources(reader,members)
        results={}
        for n,s in after.items():
            e=self._entry(n,s)
            # Any concurrent membership/identity change, including A->B->A
            # seen by another request, invalidates the old result.
            compatible=(e is entries[n] and _key(before[n])==_key(s)
                        and before[n].states==s.states)
            old=e.last if _usable(e.last,start) else Presence(GAP)
            hist=Presence(GAP)
            if compatible and data is not None and s.trackers and not s.unresolved:
                try:
                    hist=replay(tuple(r.entity_id for r in s.trackers),data,start,end)
                except (TypeError,ValueError,OverflowError):
                    hist=Presence(GAP)
            selected=_recent(old,hist,start) if not s.unresolved else Presence(GAP)
            if s.live in KNOWN:
                at=selected.changed_at if selected.state==s.live else None
                if at is not None and at<start:
                    at=None
                # Observation time is not transition time. It is only used
                # to guard expiry and competing history results.
                p=Presence(s.live,at,end)
                if not s.unresolved and (e.last.confirmed_until is None or e.last.confirmed_until<=end):
                    e.last=p
            elif not s.unresolved and s.trackers and _usable(selected,start):
                at=selected.changed_at if selected.changed_at is not None and selected.changed_at>=start else None
                p=Presence(selected.state,at,selected.confirmed_until,True)
                if e.last.confirmed_until is None or e.last.confirmed_until<=selected.confirmed_until:
                    e.last=Presence(selected.state,at,selected.confirmed_until)
            else:
                p=Presence(GAP)
            results[n]=MemberPresence(s.configured,p)
        return MappingProxyType(results)
