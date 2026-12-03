"""Resolve dynamic Wi-Fi sources from confirmed member bindings.

Person membership is read anew on every request. A router source is proven
by live source_type, a known registry integration, or a previously verified
registry identity. No entity name, MAC, GPS state or Person state is used
as presence evidence.
"""
from dataclasses import dataclass
from ...core.bindings import EntityRef
from .presence_history import GAP,aggregate

# Known integration semantics, not a fixed list of entity IDs.
ROUTER_PLATFORMS=frozenset(("miwifi",))
MAX_TRACKERS=32

@dataclass(frozen=True,slots=True)
class Sources:
    anchors:tuple=()
    trackers:tuple=()
    states:tuple=()
    unresolved:bool=False
    configured:bool=False

    @property
    def live(self):
        return aggregate((*self.states,*((GAP,) if self.unresolved else ())))

    @property
    def key(self):
        return (tuple(sorted(r.identity for r in self.anchors)),
                tuple(sorted(r.identity for r in self.trackers)),self.unresolved)

def resolve_sources(refs,read,reference,platform,known_router=()):
    """Return one synchronous identity-checked source snapshot.

    Missing or ambiguous memberships block historical recovery. Existing
    direct tracker bindings remain supported, but when a Person is bound
    its membership alone defines the dynamic source set.
    """
    if not refs:
        return Sources()
    refs=tuple(refs)
    anchors=tuple(r for r in refs if isinstance(r,EntityRef) and r.entity_id.startswith("person."))
    unresolved=any(r is None for r in refs)
    candidates=[]
    if anchors:
        for ref in anchors:
            row=read(ref)
            ids=row.attributes.get("device_trackers") if row is not None else None
            if (not isinstance(ids,(list,tuple)) or len(ids)>MAX_TRACKERS
                    or any(not isinstance(e,str) or not e.startswith("device_tracker.") for e in ids)):
                unresolved=True
                continue
            for eid in dict.fromkeys(ids):
                try:
                    candidates.append(reference(eid))
                except (TypeError,ValueError):
                    unresolved=True
        # Person is authoritative, so removed children cannot be resurrected
        # by a redundant legacy direct binding.
    else:
        candidates=[r for r in refs if isinstance(r,EntityRef) and r.entity_id.startswith("device_tracker.")]
    if len(candidates)>MAX_TRACKERS:
        return Sources(anchors or tuple(r for r in refs if isinstance(r,EntityRef)),unresolved=True,configured=True)
    selected={}
    for ref in candidates:
        row=read(ref)
        source=row.attributes.get("source_type") if row is not None else None
        if source is not None and source!="router":
            # GPS and other explicitly non-router source types do not count.
            continue
        if (source=="router" or platform(ref) in ROUTER_PLATFORMS
                or (ref.registry_id is not None and ref.identity in known_router)):
            resolved=row.ref if row is not None else ref
            selected[resolved.identity]=(resolved,row.state if row is not None else GAP)
        else:
            # Unclassified trackers are not treated as disconnected.
            unresolved=True
    pairs=tuple(selected[k] for k in sorted(selected))
    return Sources(anchors or tuple(r for r in refs if isinstance(r,EntityRef)),
                   tuple(r for r,_ in pairs),tuple(s for _,s in pairs),unresolved,True)
