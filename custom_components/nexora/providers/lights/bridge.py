"""Opt-in compatibility bridge for the existing registered light catalog.

Uses the already fingerprint-verified local mapping, never executes its template.
No fallback to the legacy handler for an owned native query after a failure.
"""
import asyncio
from dataclasses import dataclass
from datetime import datetime,timezone
from time import monotonic

from ...core.bindings import (BindingSnapshot,DeviceBinding,RoleBinding,
    BindingOrigin,BindingDisposition)
from ...core.targets import TargetRef,TargetKind
from ...core.models import QueryRequest,QueryStep,QueryPlan
from ...core.registry import CapabilityRegistry
from ...core.execution import ExecutionContext,QuerySuperseded
from ...core.quality import QueryStatus
from ...data_access.ha_reader import HAEntityReader
from ...executor import ExecutionResult
from ...diagnostic_ids import BUILTIN_IDS
from ...plan_executor import LIGHT_NAMES
from . import LightsProvider,Scope,FIXTURE_METRICS,SCOPE_METRICS
from .render import render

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

class NativeLightsBridge:
    def __init__(self,reader_factory=HAEntityReader.from_hass):
        self.reader_factory=reader_factory
        self._key=None
        self._profile=None

    def owns(self,cid):
        return cid in OWNED

    def profile(self,data,reader):
        key=source_key(data)
        if key!=self._key:
            profile=build_profile(key,reader)
            self._key,self._profile=key,profile
        return self._profile

    async def async_execute(self,hass,resolver,cap,reply,language,response_factory,*,current):
        try:
            if not current():
                raise QuerySuperseded()
            # This is local read-only metadata and state access, not native
            # Intent execution. The existing visibility/route checks still apply.
            data=resolver.extractor.data.get("LuxeLightQuery")
            if data is None:
                return ExecutionResult(error="内置灯光映射不可用，请保留原有灯光意图库或关闭内置灯光模式。")
            reader=self.reader_factory(hass)
            profile=self.profile(data,reader)
            request=request_for(cap,reply,profile,resolver.targets)
            context=ExecutionContext(profile.bindings,reader,None,datetime.now(timezone.utc),
                monotonic()+5,0,current)
            async with asyncio.timeout(5):
                specs=await profile.provider.async_capabilities(profile.bindings)
                registry=CapabilityRegistry(0,specs)
                spec=registry.resolve(request)
                if spec is None:
                    raise ValueError("Unregistered native light metric")
                registry.validate_plan(QueryPlan((QueryStep("native",spec.id,spec.provider_id,request),)))
                result=await profile.provider.async_query(request,context)
                context.checkpoint()
            if result.status!=QueryStatus.COMPLETED:
                return ExecutionResult(error="内置灯光查询不可用，请检查设备绑定。")
            response=response_factory(language=language)
            response.async_set_speech(render(result,profile.names.__getitem__))
            return ExecutionResult(response=response)
        except QuerySuperseded:
            return ExecutionResult(error="查询会话已更新。")
        except TimeoutError:
            return ExecutionResult(error="内置灯光查询超时。")
        except Exception:
            return ExecutionResult(error="内置灯光查询暂时失败，请检查映射及设备绑定。")
