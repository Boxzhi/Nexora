"""Archived template-backed capability resolver; test reference only."""
import re
from time import monotonic
from .capability import DIM,KNOWN,BINDING_ID

UNKNOWN = object()
ENTITY_ID = re.compile(r"[a-z][a-z0-9_]*\.[a-z0-9_]+\Z")

def validate_bindings(raw):
    if not isinstance(raw,dict):
        raise ValueError("Invalid bindings")
    result={}
    for key,value in raw.items():
        if not isinstance(key,str) or not BINDING_ID.fullmatch(key):
            raise ValueError("Invalid binding key")
        if value is None:
            result[key]=None
        elif isinstance(value,(list,tuple)) and value and all(isinstance(v,str) and ENTITY_ID.fullmatch(v) for v in value):
            result[key]=tuple(value)
        else:
            raise ValueError("Binding must be null or a non-empty entity ID list")
    return result

class Resolver:
    """Keep unknown/temporarily unavailable capabilities visible.

    Explicitly empty local bindings are authoritative. A configured ID that is
    temporarily absent in the state machine is not proof of removal.
    """
    def __init__(self, bindings=None, clock=monotonic, ttl=300):
        self.bindings=validate_bindings(bindings or {})
        self.extractor=None
        self.clock,self.ttl=clock,ttl
        self.targets={}
        self.modes={}
        self.language=None
        self.expires=0

    def invalidate(self):
        self.expires=0

    def replace_targets(self, language, targets):
        self.targets={**self.targets,**targets} if self.language==language else dict(targets)
        self.language=language
        self.expires=self.clock()+self.ttl
        self.modes={k:v for k,v in self.modes.items() if k in self.targets.values()}

    def needs_refresh(self, language):
        return self.language!=language or self.clock()>=self.expires

    def observe(self, entity, state):
        if state is None or getattr(state,"state",None) not in {"on","off"}:
            return
        raw=state.attributes.get("supported_color_modes")
        if isinstance(raw,(list,tuple,set,frozenset)) and raw and all(isinstance(x,str) and x in KNOWN for x in raw):
            self.modes[entity]=frozenset(raw)
        # Missing/partial attributes must not change numbering when a light
        # is switched off or temporarily disconnected. Only valid new metadata
        # supersedes the last authoritative mode set.

    def assess(self, cap, get_state):
        """Return the status and non-identifying evidence behind it.

        Unknown is not absence. Cached light modes remain authoritative
        through transient disconnects, just as in the previous resolver.
        """
        result="visible"
        reasons=[]
        for rule in cap.get("requires",[]):
            if rule["kind"]=="binding":
                key=rule["key"]
                if key in self.bindings:
                    ids=self.bindings[key]
                    source="explicit"
                elif self.extractor is not None:
                    ids=self.extractor.binding(cap,self.targets)
                    source="verified_template"
                    if ids is UNKNOWN:
                        reasons.append({"code":"binding_unknown"})
                        continue
                else:
                    reasons.append({"code":"binding_unknown"})
                    continue
                if not ids:
                    code="explicit_binding_empty" if source=="explicit" else "verified_binding_empty"
                    if source=="verified_template" and cap.get("intent")=="LuxeHomeQuery" and cap.get("slots",{}).get("luxe_home_query")=="windows":
                        code="verified_window_branch_unimplemented"
                    return {"status":"hidden","reasons":reasons+[{"code":code}]}
                if all((s:=get_state(e)) is None or s.state in {"unknown","unavailable"} for e in ids):
                    result="temporary"
                    reasons.append({"code":"binding_temporarily_unavailable","source":source})
            elif rule["kind"]=="native_light":
                entity=self.targets.get(cap["category"])
                if not entity:
                    reasons.append({"code":"native_target_unresolved"})
                    continue
                state=get_state(entity)
                self.observe(entity,state)
                modes=self.modes.get(entity)
                feature=rule["feature"]
                raw=getattr(state,"attributes",{}).get("supported_color_modes") if state is not None else None
                fresh=(state is not None and getattr(state,"state",None) in {"on","off"}
                    and isinstance(raw,(list,tuple,set,frozenset)) and raw
                    and all(isinstance(x,str) and x in KNOWN for x in raw))
                if modes and ((feature=="brightness" and not modes & DIM) or (feature=="color_temp" and "color_temp" not in modes)):
                    return {"status":"hidden","reasons":reasons+[{"code":"native_feature_unsupported",
                        "feature":feature,"supported_color_modes":sorted(modes),
                        "metadata":"current" if fresh else "cached"}]}
                if not modes:
                    reasons.append({"code":"native_modes_unknown"})
                if state is None or state.state in {"unknown","unavailable"}:
                    result="temporary"
                    reasons.append({"code":"native_target_temporarily_unavailable"})
        return {"status":result,"reasons":reasons}

    def status(self, cap, get_state):
        return self.assess(cap,get_state)["status"]
