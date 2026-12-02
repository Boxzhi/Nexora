"""Native appliance provider, typed facts and compatibility speech."""
from dataclasses import dataclass,replace
from types import MappingProxyType
from ...core.bindings import BindingSnapshot,DeviceBinding,RoleBinding,BindingOrigin,BindingDisposition
from ...core.targets import TargetRef,TargetKind,identifier
from ...core.periods import PeriodKind,PeriodSpec
from ...core.quality import QueryResult,QueryStatus,Limitation
from ...core.models import QueryRequest
from ...discovery.capabilities import _spec
from . import washer,climate,bath_heater,airer,fan,purifier
from .contract import ROLES,METRICS,CAPABILITIES
from .readings import Readings,read_roles
from .result import Report

KINDS=MappingProxyType({"w":"washer","m":"climate","s":"climate","b":"bathroom_heater",
                        "a":"clothes_airer","f":"fan","p":"water_purifier"})
EVALUATORS=MappingProxyType({"w":washer.evaluate,"m":climate.evaluate,"s":climate.evaluate,
    "b":bath_heater.evaluate,"a":airer.evaluate,"f":fan.evaluate,"p":purifier.evaluate})
ATTRIBUTES=MappingProxyType({
    "m":frozenset(("current_temperature","temperature","fan_mode","hvac_action","swing_mode","preset_mode")),
    "s":frozenset(("current_temperature","temperature","fan_mode","hvac_action","swing_mode","preset_mode")),
    "b":frozenset(("current_temperature","preset_mode")),
    "a":frozenset(("event_type",airer.POS_ATTR)),
    "f":frozenset(("percentage","preset_mode")),
})
LIFETIME=frozenset(("totalwater","totalenergy","cycles"))
DEVICE_TARGETS=MappingProxyType({d:TargetRef(TargetKind.DEVICE,"legacy:appliance:"+d) for d in ROLES})
AC_TARGET=TargetRef(TargetKind.DEVICE_GROUP,"legacy:appliance:ac")
TARGETS=MappingProxyType({**DEVICE_TARGETS,"ac":AC_TARGET})
BY_TARGET=MappingProxyType({t:d for d,t in TARGETS.items()})

def period_for(device,metric):
    return PeriodSpec(PeriodKind.LIFETIME) if device=="w" and metric in LIFETIME else None

def source_key(data):
    if not isinstance(data,dict) or not data or set(data)-set(ROLES):
        raise ValueError("Invalid appliance mapping")
    rows=[]
    for device,entry in sorted(data.items()):
        if type(entry) is not dict or set(entry)!={"name","ids"} or not isinstance(entry["ids"],dict):
            raise ValueError("Invalid appliance mapping entry")
        identifier(entry["name"])
        if set(entry["ids"])-set(ROLES[device]):
            raise ValueError("Unknown appliance role")
        ids=[]
        for role,eid in sorted(entry["ids"].items()):
            if eid is None or eid=="":
                continue
            from ...core.bindings import EntityRef
            EntityRef(eid)
            ids.append((role,eid))
        rows.append((device,entry["name"],tuple(ids)))
    return tuple(rows)

def build_bindings(rows,reader):
    bindings=[]
    for device,name,ids in rows:
        roles=tuple(RoleBinding(role,(reader.reference(eid),)) for role,eid in ids)
        if roles:
            kind=KINDS[device]
            bindings.append(DeviceBinding(TARGETS[device],kind,name,"legacy."+kind,roles,
                BindingOrigin.LEGACY,BindingDisposition.ACTIVE))
    return BindingSnapshot(0,tuple(bindings))

@dataclass(frozen=True,slots=True)
class NativeReply:
    result:QueryResult
    speech:str | None=None

class ApplianceProvider:
    provider_id="native.appliances"

    async def async_setup(self):
        pass

    async def async_unload(self):
        pass

    def binding(self,bindings,device):
        if device not in DEVICE_TARGETS:
            return None
        b=bindings.active(TARGETS[device])
        if b is None or b.kind!=KINDS[device] or b.adapter_id!="legacy."+KINDS[device]:
            return None
        if any(role.role not in ROLES[device] or len(role.entities)!=1 or role.entities[0].attribute
               is not None for role in b.roles):
            return None
        return b

    async def async_capabilities(self,bindings):
        devices=[d for d in ROLES if self.binding(bindings,d)]
        if "m" in devices and "s" in devices:
            devices.append("ac")
        return tuple(replace(_spec(self.provider_id,"appliance",TARGETS[d],q,"appliance."+q),
                periods=(PeriodKind.LIFETIME,) if period_for(d,q) else (None,))
            for d in devices for q in sorted(METRICS[d]))

    async def _report(self,context,device,metric):
        binding=self.binding(context.bindings,device)
        if binding is None:
            raise ValueError("Appliance not bound")
        refs={r.role:r.entities[0] for r in binding.roles}
        readings=await read_roles(context.entity_reader,device,refs,ATTRIBUTES.get(device,frozenset()))
        context.checkpoint()
        return binding.name,Report(readings,binding.target,metric,context.now)

    async def async_evaluate(self,request,context):
        context.checkpoint()
        def limited(status,code):
            return NativeReply(QueryResult(request,status,limitations=(Limitation(code,request.target,request.metric),)))
        d=BY_TARGET.get(request.target)
        q=request.metric
        if (request.family!="appliance" or d is None or q not in METRICS[d] or request.parameters
                or request.period!=period_for(d,q)):
            return limited(QueryStatus.UNSUPPORTED,"invalid_appliance_request")
        members=("m","s") if d=="ac" else (d,)
        if not all(self.binding(context.bindings,k) for k in members):
            return limited(QueryStatus.NOT_CONFIGURED,"appliance_not_bound")
        if context.entity_reader is None:
            return limited(QueryStatus.ERROR,"reader_unavailable")
        if d=="ac":
            reports=[await self._report(context,k,q) for k in members]
            evaluated=climate.aggregate(q,reports,Report(Readings({}),AC_TARGET,q,context.now))
        else:
            name,report=await self._report(context,d,q)
            evaluated=EVALUATORS[d](name,q,report)
        context.checkpoint()
        observations=tuple(replace(o,period=request.period) if request.period and o.metric.startswith("result.") else o
                           for o in evaluated.observations)
        return NativeReply(QueryResult(request,QueryStatus.COMPLETED,observations,
            limitations=evaluated.limitations),evaluated.speech)

    async def async_query(self,request,context):
        return (await self.async_evaluate(request,context)).result

def render(reply):
    if reply.result.status!=QueryStatus.COMPLETED or not reply.speech:
        raise ValueError("No completed appliance reply")
    return reply.speech

def request_for(cap,reply):
    cid=cap.get("id")
    pair=CAPABILITIES.get(cid)
    if pair is None:
        raise ValueError("Unregistered appliance capability")
    device,metric=pair
    slots={"luxe_appliance_device":device,"luxe_appliance_query":metric}
    if (cap.get("intent")!="LuxeApplianceQuery" or cap.get("read_only") is not True
            or cap.get("parameter") or cap.get("parameter_slots") or cap.get("native_slots")
            or cap.get("slots")!=slots or reply.capability!=cid or reply.slots!=slots
            or reply.sentence!=cap.get("sentence")):
        raise ValueError("Mismatched appliance capability")
    return QueryRequest("appliance",TARGETS[device],metric,period_for(device,metric))
