"""Registered light request conversion and profile construction shared by runtime and migration."""
from dataclasses import dataclass
from ...core.bindings import (BindingSnapshot,DeviceBinding,RoleBinding,
    BindingOrigin,BindingDisposition)
from ...core.targets import TargetRef,TargetKind
from ...core.models import QueryRequest
from ...diagnostic_ids import BUILTIN_IDS
from ...plan_executor import LIGHT_NAMES
from . import LightsProvider,Scope,FIXTURE_METRICS,SCOPE_METRICS

OWNED=frozenset(cid for cid in BUILTIN_IDS if cid.startswith("lights."))

@dataclass(frozen=True,slots=True)
class Profile:
    bindings:BindingSnapshot
    provider:LightsProvider
    names:dict
    fixtures:dict
    scopes:dict

def source_key(data):
    if not isinstance(data,dict) or not data or len(data)>1000:
        raise ValueError("Missing verified light mapping")
    result=[]
    for eid,row in data.items():
        if (not isinstance(eid,str) or not eid.startswith("light.") or type(row) is not list
                or len(row)!=2 or not all(type(v) is str for v in row)
                or row[1] not in LIGHT_NAMES or row[1]=="all"):
            raise ValueError("Invalid light mapping")
        result.append((eid,row[0],row[1]))
    return tuple(result)

def build_profile(rows,reader):
    bindings,names,fixtures,groups=[],{},{},{"all":[]}
    for eid,name,area in rows:
        ref=reader.reference(eid)
        prefix,value=ref.identity
        target=TargetRef(TargetKind.FIXTURE,prefix+":"+value)
        bindings.append(DeviceBinding(target,"light",name,"ha.light",
            (RoleBinding("light",(ref,)),),BindingOrigin.LEGACY,BindingDisposition.ACTIVE,
            area_id=area))
        names[target]=name
        fixtures[eid]=target
        groups["all"].append(target)
        groups.setdefault(area,[]).append(target)
    scopes={}
    definitions=[]
    for key,members in groups.items():
        target=TargetRef(TargetKind.HOME if key=="all" else TargetKind.AREA,key)
        scopes[key]=target
        names[target]=LIGHT_NAMES[key]
        definitions.append(Scope(target,names[target],tuple(members)))
    return Profile(BindingSnapshot(0,tuple(bindings)),LightsProvider(tuple(definitions)),names,fixtures,scopes)

def request_for(cap,reply,profile,targets):
    cid=cap.get("id")
    if (cid not in OWNED or cap.get("intent")!="LuxeLightQuery" or cap.get("read_only") is not True
            or cap.get("parameter") or reply.capability!=cid or reply.slots!=cap.get("slots")
            or reply.sentence!=cap.get("sentence")):
        raise ValueError("Unregistered native light query")
    slots=cap["slots"]
    metric=slots.get("light_query")
    if metric in FIXTURE_METRICS:
        category=cap.get("category")
        if (cid!=category+"."+metric or not category.startswith("lights.fixtures.")
                or set(slots)!={"light_query"} or cap.get("native_slots")!={"luxe_light_id":"light"}):
            raise ValueError("Invalid fixture query")
        target=profile.fixtures.get(targets.get(category))
    elif metric in SCOPE_METRICS:
        scope=slots.get("luxe_light_scope")
        expected=("lights.abnormal." if metric in {"offline","abnormal"} and scope=="all" else
                  "lights.all." if scope=="all" else "lights.rooms."+str(scope)+".")+metric
        if (cid!=expected or set(slots)!={"light_query","luxe_light_scope"} or cap.get("native_slots")):
            raise ValueError("Invalid light scope query")
        target=profile.scopes.get(scope)
    else:
        raise ValueError("Invalid light query metric")
    if target is None:
        raise ValueError("Native light target not mapped")
    return QueryRequest("lights",target,metric)
