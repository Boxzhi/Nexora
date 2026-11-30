"""Native lights: no Intent Script, HA services or natural-language processing."""
from dataclasses import dataclass
from math import isfinite
from ...core.bindings import BindingSnapshot,BindingDisposition
from ...core.targets import TargetRef,TargetKind,identifier
from ...core.models import QueryRequest
from ...core.quality import (QueryResult,QueryStatus,Observation,Coverage,
    DataQuality,Limitation,SourceRef)
from ...discovery.capabilities import (LIGHT_SCOPE_METRICS,LIGHT_FIXTURE_METRICS,
    _spec)

DIM=frozenset({"brightness","color_temp","hs","xy","rgb","rgbw","rgbww","white"})
ATTRS=frozenset({"supported_color_modes","color_mode","brightness","color_temp_kelvin","color_temp"})
SCOPE_METRICS=frozenset(k for k,_ in LIGHT_SCOPE_METRICS)
FIXTURE_METRICS=frozenset(k for k,_ in LIGHT_FIXTURE_METRICS)

def number(value,lower,upper,*,exclusive_lower=False):
    return (type(value) in (int,float) and
            (lower<value if exclusive_lower else lower<=value) and value<=upper
            and (type(value) is int or isfinite(value)))

def _state(snapshot):
    if snapshot is None:
        return None,DataQuality.UNKNOWN
    if snapshot.state=="unavailable":
        return None,DataQuality.UNAVAILABLE
    if snapshot.state not in {"on","off"}:
        return None,DataQuality.UNKNOWN
    return snapshot.state,DataQuality.VALID

def fixture_facts(metric,target,snapshot,now):
    state,quality=_state(snapshot)
    source=SourceRef("entity",snapshot.ref.entity_id) if snapshot else None
    stamp=snapshot.last_updated if snapshot else None
    def fact(key,value,q,unit=None):
        return Observation(key,target,value,unit,q,source,stamp,now)
    facts=[fact("state",state,quality)]
    if metric=="single_state":
        return tuple(facts),()
    code=None
    value=None
    unit="%" if metric=="brightness" else "K"
    if quality!=DataQuality.VALID:
        code="state_unavailable" if quality==DataQuality.UNAVAILABLE else "state_unknown"
    else:
        raw=snapshot.value("supported_color_modes")
        modes=frozenset(raw) if isinstance(raw,(tuple,frozenset)) and raw and all(isinstance(m,str) for m in raw) else frozenset()
        if not modes:
            quality,code=DataQuality.UNKNOWN,"support_unknown"
        elif not (modes&DIM if metric=="brightness" else "color_temp" in modes):
            quality,code=DataQuality.CAPABILITY_LIMITED,"unsupported"
        elif state=="off":
            quality,code=DataQuality.STATE_LIMITED,"off"
        elif metric=="temperature" and snapshot.value("color_mode")!="color_temp":
            quality,code=DataQuality.STATE_LIMITED,"not_color_temp_mode"
        elif metric=="brightness":
            raw=snapshot.value("brightness")
            if number(raw,0,255):
                value=round(raw*100/255)
            else:
                quality,code=DataQuality.INVALID,"invalid_value"
        else:
            kelvin=snapshot.value("color_temp_kelvin")
            mired=snapshot.value("color_temp")
            if number(kelvin,0,100000,exclusive_lower=True):
                value=round(kelvin)
            elif number(mired,10,1000000):
                value=round(1000000/mired)
            else:
                quality,code=DataQuality.INVALID,"invalid_value"
    facts.append(fact(metric,value,quality,unit))
    return tuple(facts),(Limitation(code,target,metric),) if code else ()

@dataclass(frozen=True,slots=True)
class Scope:
    target:TargetRef
    name:str
    members:tuple[TargetRef,...]

    def __post_init__(self):
        identifier(self.name)
        if (self.target.kind not in {TargetKind.HOME,TargetKind.AREA} or
            type(self.members) is not tuple or not self.members or len(self.members)>1000 or
            any(m.kind!=TargetKind.FIXTURE for m in self.members) or
            len(set(self.members))!=len(self.members)):
            raise ValueError("Invalid light scope")

class LightsProvider:
    provider_id="native.lights"
    def __init__(self,scopes:tuple[Scope,...]):
        if type(scopes) is not tuple or not all(isinstance(s,Scope) for s in scopes):
            raise ValueError("Invalid light scopes")
        if len({s.target for s in scopes})!=len(scopes):
            raise ValueError("Duplicate light scope")
        self.scopes={s.target:s for s in scopes}

    async def async_setup(self):
        pass

    async def async_unload(self):
        pass

    def _fixture(self,bindings,target):
        b=bindings.active(target)
        if not b or b.kind!="light" or b.adapter_id!="ha.light" or target.kind!=TargetKind.FIXTURE:
            return None
        refs=b.entities_for("light")
        if len(refs)!=1 or not refs[0].entity_id.startswith("light.") or refs[0].attribute is not None:
            return None
        return b

    async def async_capabilities(self,bindings:BindingSnapshot):
        result=[]
        for b in bindings.bindings:
            if self._fixture(bindings,b.target):
                result.extend(_spec(self.provider_id,"lights",b.target,m,d) for m,d in LIGHT_FIXTURE_METRICS)
        for scope in self.scopes.values():
            if all(self._fixture(bindings,m) for m in scope.members):
                result.extend(_spec(self.provider_id,"lights",scope.target,m,d) for m,d in LIGHT_SCOPE_METRICS)
        return tuple(result)

    async def async_query(self,request,context):
        context.checkpoint()
        def limited(status,code):
            return QueryResult(request,status,limitations=(Limitation(code,request.target,request.metric),))
        if (request.family!="lights" or request.period is not None or request.parameters or request.metric is None):
            return limited(QueryStatus.UNSUPPORTED,"invalid_light_request")
        bindings=context.bindings
        if request.metric in FIXTURE_METRICS:
            b=self._fixture(bindings,request.target)
            if not b:
                return limited(QueryStatus.NOT_CONFIGURED,"light_not_bound")
            if context.entity_reader is None:
                return limited(QueryStatus.ERROR,"reader_unavailable")
            rows=await self._read(context.entity_reader,b.entities_for("light"))
            context.checkpoint()
            facts,limits=fixture_facts(request.metric,request.target,rows[0],context.now)
            return QueryResult(request,QueryStatus.COMPLETED,facts,limitations=limits)
        scope=self.scopes.get(request.target)
        if request.metric not in SCOPE_METRICS:
            return limited(QueryStatus.UNSUPPORTED,"unsupported_light_metric")
        if not scope:
            return limited(QueryStatus.NOT_CONFIGURED,"light_scope_not_bound")
        members=[self._fixture(bindings,t) for t in scope.members]
        if not all(members):
            return limited(QueryStatus.NOT_CONFIGURED,"scope_member_not_bound")
        refs=tuple(b.entities_for("light")[0] for b in members)
        if len({r.identity for r in refs})!=len(refs):
            return limited(QueryStatus.ERROR,"duplicate_light_source")
        total=Observation("total",scope.target,len(members),"group",DataQuality.VALID,read_at=context.now)
        if request.metric=="total":
            return QueryResult(request,QueryStatus.COMPLETED,(total,))
        if context.entity_reader is None:
            return limited(QueryStatus.ERROR,"reader_unavailable")
        rows=await self._read(context.entity_reader,refs)
        context.checkpoint()
        groups={"on":[],"off":[],"unavailable":[],"unknown":[]}
        facts=[total]
        for target,row in zip(scope.members,rows):
            state,q=_state(row)
            group=state if state is not None else ("unavailable" if q==DataQuality.UNAVAILABLE else "unknown")
            groups[group].append(target)
            facts.append(Observation("state",target,state,None,q,
                SourceRef("entity",row.ref.entity_id) if row else None,
                row.last_updated if row else None,context.now))
        missing=len(groups["unknown"])+len(groups["unavailable"])
        for group,targets in groups.items():
            quality=DataQuality.PARTIAL if missing and group in {"on","off"} else DataQuality.VALID
            facts.append(Observation(group+"_members",scope.target,tuple(targets),None,quality,read_at=context.now))
        for key,opposite in (("all_on","off"),("all_off","on")):
            value=False if groups[opposite] else None if missing else True
            facts.append(Observation(key,scope.target,value,None,
                DataQuality.UNKNOWN if value is None else DataQuality.VALID,read_at=context.now))
        coverage=Coverage("state",scope.target,len(members)-missing,len(members),
            tuple(t.id for t in groups["unavailable"]+groups["unknown"]))
        return QueryResult(request,QueryStatus.COMPLETED,tuple(facts),(coverage,))

    @staticmethod
    async def _read(reader,refs):
        selected=getattr(reader,"async_read_selected",None)
        rows=await selected(refs,ATTRS) if callable(selected) else await reader.async_read_many(refs)
        if type(rows) is not tuple or len(rows)!=len(refs):
            raise ValueError("Misaligned light state batch")
        for ref,row in zip(refs,rows):
            if row is not None and (row.ref.identity!=ref.identity or row.ref.attribute!=ref.attribute):
                raise ValueError("Mismatched light state identity")
        return rows
