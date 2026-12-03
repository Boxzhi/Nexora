"""Pure member-level Wi-Fi history replay (no HA I/O or device identities).

History rows are (UTC epoch seconds, state). A carried initial row anchors
the interval, not a connection event. GPS and source resolution belong to the
caller. Unknown gaps do not themselves create a connection/disconnection.
"""
from dataclasses import dataclass
from itertools import groupby
from math import isfinite

KNOWN=frozenset(("home","not_home"))
GAP="unavailable"
HANDOVER_SECONDS=2

@dataclass(frozen=True,slots=True)
class Presence:
    state:str
    changed_at:float|None=None
    confirmed_until:float|None=None
    stale:bool=False

def aggregate(states):
    states=tuple(states)
    if "home" in states:
        return "home"
    if states and all(s=="not_home" for s in states):
        return "not_home"
    return GAP

def _time(value):
    return type(value) in (float,int) and isfinite(value)

def merged_states(ids,history,start,end):
    """Merge all currently selected sources; missing history is a gap."""
    ids=tuple(dict.fromkeys(ids))
    if not ids or not _time(start) or not _time(end) or end<start:
        return ()
    events=[]
    for eid in ids:
        points={}
        for at,state in history.get(eid,()):
            if not _time(at) or at>end:
                continue
            state=state if isinstance(state,str) and state in KNOWN else GAP
            # Conflicting records at exactly the same instant are not evidence.
            points[at]=state if at not in points or points[at]==state else GAP
        earlier=[at for at in points if at<start]
        if earlier and start not in points:
            points[start]=points[max(earlier)]
        events.extend((at,eid,state) for at,state in points.items() if at>=start)
    events.sort()
    states=dict.fromkeys(ids,GAP)
    result=[]
    for at,batch in groupby(events,key=lambda x:x[0]):
        for _,eid,state in batch:
            states[eid]=state
        state=aggregate(states.values())
        if not result or result[-1][1]!=state:
            result.append((at,state))
    return tuple(result)

def coalesce(rows,combined,end):
    """Mirror the card's two-second handover and gap-recovery rules."""
    if not rows:
        return ()
    result=[rows[0]]
    last=rows[0][1] if rows[0][1] in KNOWN else None
    i=1
    while i<len(rows):
        before=result[-1][1]
        at,first=rows[i]
        recovery=before not in KNOWN and last is not None
        if first not in KNOWN or (not recovery and (not combined or before not in KNOWN)):
            result.append(rows[i])
            if first in KNOWN:
                last=first
            i+=1
            continue
        limit=at+HANDOVER_SECONDS
        j=i+1
        last_valid=i
        while j<len(rows) and rows[j][0]<=limit and (recovery or rows[j][1] in KNOWN):
            if rows[j][1] in KNOWN:
                last_valid=j
            j+=1
        final=rows[last_valid][1]
        if recovery:
            if end<limit and j==len(rows) and any(
                    s in KNOWN and s!=last for _,s in rows[i:j]):
                break
            result.append(next(row for row in rows[i:last_valid+1] if row[1]==final))
            last=final
            if last_valid<j-1:
                result.append(rows[last_valid+1])
        elif final!=before:
            result.append(next(row for row in rows[i:j] if row[1]==final))
            last=final
        i=j
    return tuple(result)

def replay(ids,history,start,end):
    """Return the last confirmed aggregate and its last observed transition.

    With no opposite-state anchor, changed_at remains None. An unknown gap
    followed by the same state preserves the original transition time.
    """
    ids=tuple(dict.fromkeys(ids))
    rows=coalesce(merged_states(ids,history,start,end),len(ids)>1,end)
    state=GAP
    changed=None
    confirmed=None
    for i,(at,value) in enumerate(rows):
        if value not in KNOWN:
            continue
        if state in KNOWN and value!=state:
            changed=at
        state=value
        confirmed=rows[i+1][0] if i+1<len(rows) else end
    return Presence(state,changed,confirmed)

def resolve(live,recovered,cutoff):
    """Live state wins. Only compatible verified history supplies a time."""
    valid=(recovered.state in KNOWN and _time(recovered.confirmed_until)
           and recovered.confirmed_until>=cutoff)
    if live in KNOWN:
        at=recovered.changed_at if valid and recovered.state==live else None
        return Presence(live,at,recovered.confirmed_until if valid and recovered.state==live else None)
    if valid:
        return Presence(recovered.state,recovered.changed_at,recovered.confirmed_until,True)
    return Presence(GAP)
