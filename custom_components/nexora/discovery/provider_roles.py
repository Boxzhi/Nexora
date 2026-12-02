"""Reviewable semantic role proposals; no execution, persistence or vendor I/O."""
from collections import defaultdict
from dataclasses import dataclass,replace
from types import MappingProxyType
import unicodedata
from ..binding_extractor import extract
from ..core.bindings import BindingDisposition,BindingOrigin,DeviceBinding,EntityRef,RoleBinding
from ..core.targets import TargetKind,TargetRef
from ..registered_recognition import FIXTURE_ALIASES
from ..providers.appliances.contract import ROLES
from ..providers.appliances.provider import source_key as appliance_key
from ..providers.lights.contract import source_key as light_key
from ..providers.home import bindings as home
from ..providers.utilities.bindings import extract as utility_extract
from .resolver import IdentityResolver
from .adapters import discover_adapters

# Domain constraints verified against Appliance v1.0.0, not vendor semantics.
APP_DOMAINS={
 "w":dict(power="switch",cycle="binary_sensor",phase="sensor",mode="sensor",program="select",door="binary_sensor",lock="binary_sensor",child="switch",hh="sensor",mm="sensor",message="sensor",temp="number",spin="number",rinse="sensor",detergent="sensor",softener="sensor",water="sensor",energy="sensor",totalwater="sensor",totalenergy="sensor",cycles="sensor"),
 "m":{"main":"climate"},"s":{"main":"climate"},
 "b":dict(main="climate",light="light",heat="switch",blow="switch",vent="switch",heatlevel="select",ventlevel="select",blowlevel="select",fault="sensor",sterilize="sensor",steriletime="sensor",lighttimer="switch",lightremain="sensor",heattimer="switch",heatremain="sensor",temp="sensor",target="number"),
 "a":dict(main="cover",final="event",moving="event",speed="sensor",upper="number",lower="number",fault="sensor",light="light"),
 "f":dict(main="fan",light="light",natural="select"),
 "p":dict(main="sensor",ppc="sensor",ro="sensor",ppcd="sensor",rod="sensor",fault="sensor",bits="sensor",tds="sensor",temp="sensor",volume="sensor",duration="sensor",holiday="switch",mode="select"),
}
if {k:set(v) for k,v in APP_DOMAINS.items()}!={k:set(v) for k,v in ROLES.items()}:
    raise ValueError("Appliance role contract drift")
APP_NAMES={"w":"洗衣机","m":"主卧空调","s":"次卧空调","b":"浴霸","a":"晾衣机","f":"餐厅风扇","p":"净水器"}
LIGHT_ROOMS=dict(zip(FIXTURE_ALIASES,("客厅","客厅","客厅","餐厅","餐厅","主卧","次卧","儿童房","玄关","玄关","过道","厨房","卫生间","卫生间","阳台")))
SCOPES=dict(zip(("客厅","餐厅","主卧","次卧","儿童房","玄关","过道","厨房","卫生间","阳台"),("ke_ting","can_ting","zhu_wo","ci_wo","er_tong_fang","xuan_guan","guo_dao","chu_fang","wei_sheng_jian","yang_tai")))
HOME_LIGHT_KEYS=tuple(zip(home.LIGHTS,FIXTURE_ALIASES))
E_METRICS="balance daily latest_usage latest_cost year_usage year_cost history".split()
G_METRICS="balance debt latest_usage latest_cost prior_usage read meter year_usage last_pay last_pay_date last_pay_channel year_pay year_pay_count settlement tier1_price tier1_used tier1_remaining tier1_limit tier2_price tier2_used tier2_remaining tier2_limit tier3_price tier3_used fresh status payfresh bill_month prior_read update payment_update history".split()

def norm(s):
    return unicodedata.normalize("NFKC",s).casefold().strip()

@dataclass(frozen=True,slots=True)
class Group:
    id:str
    name:str
    kind:TargetKind
    domains:tuple
    multiple:tuple=()
    @property
    def target(self):
        return TargetRef(self.kind,"native:"+self.id)

def _groups():
    result={}
    def add(cid,name,domains,kind=TargetKind.DEVICE,multiple=()):
        result[cid]=Group(cid,name,kind,tuple(domains.items()),multiple)
    for k,aliases in FIXTURE_ALIASES.items():add("lights."+k,aliases[0],{"light":"light"},TargetKind.FIXTURE)
    for k,roles in APP_DOMAINS.items():add("appliance."+k,APP_NAMES[k],roles)
    for k,n,roles in (("e.j","主账户电费",E_METRICS),("e.l","第二账户电费",E_METRICS),("g","燃气费",G_METRICS),("w","水费",("balance","bill"))):
        add("utility."+k,n,{r:"sensor" for r in roles},TargetKind.ACCOUNT)
    for n in home.FAMILY:add("home.family."+n,n,{"tracker":"device_tracker|person"},TargetKind.PERSON,("tracker",))
    for n in home.CLIMATE:add("home.environment."+n,n,{"temp":"sensor","hum":"sensor"},TargetKind.AREA)
    for n in home.ROOMS:add("home.presence."+n,n,{r:"sensor" for r in ("presence","lux","present","absent")},TargetKind.AREA)
    for n in home.BATTERIES:add("home.battery."+n,n,{"battery":"sensor"})
    for n in ("厨房","阳台"):add("home.water."+n,n+"水浸",{"moisture":"sensor"})
    for n in home.CLIMATE:add("home.curtain."+n,n+"窗帘",{"cover":"cover"})
    for k,n,d in (("lock","入户门锁",{"lock":"sensor","event":"event"}),("lid","马桶盖",{"contact":"sensor"}),("heater","燃气热水器",{"main":"water_heater"}),("protector","总进线保护器",{"fault":"sensor"}),("gasdebt","燃气欠费",{"debt":"sensor"})):
        add("home."+k,n,d)
    for n,k in HOME_LIGHT_KEYS:add("home.light."+k,n,{"light":"light"},TargetKind.FIXTURE)
    for k,roles in home.APP.items():add("home.appliance."+k,APP_NAMES[k],roles)
    add("home.utility","水电气安全账户",{"e1":"sensor","e2":"sensor","g":"sensor","w":"sensor"},TargetKind.HOME)
    return MappingProxyType(result)
GROUPS=_groups()

@dataclass(frozen=True,slots=True)
class RolePreview:
    proposals:tuple
    issues:tuple
    empty:tuple
    ambiguous:tuple

class _Refs:
    def __init__(self,inventory):
        self.entries={e.ref.entity_id:e for e in inventory.entities}
    def reference(self,eid):
        raw=EntityRef(eid)
        info=self.entries.get(eid)
        return info.ref if info else raw

def proposal(cid,values,origin,*,name=None,options=()):
    spec=GROUPS[cid]
    if set(values)-dict(spec.domains).keys():raise ValueError("Unknown provider role")
    roles=[]
    for role,domain in spec.domains:
        refs=values.get(role,())
        if type(refs) is not tuple or (role not in spec.multiple and len(refs)>1):
            raise ValueError("Invalid role cardinality")
        if any(not isinstance(r,EntityRef) or r.attribute is not None or r.entity_id.split(".")[0] not in domain.split("|") for r in refs):
            raise ValueError("Invalid role domain")
        if refs:roles.append(RoleBinding(role,refs))
    return DeviceBinding(spec.target,"provider."+cid,spec.name if name is None else name,
        "native.role",tuple(roles),origin,BindingDisposition.CANDIDATE,options=options)

def _legacy(sources,inventory):
    reader=_Refs(inventory)
    result=[]
    issues=[]
    def add(cid,raw,**kw):
        vals={}
        for r,v in raw.items():
            if v is None or v=="":continue
            ids=v if isinstance(v,(tuple,list)) else (v,)
            vals[r]=tuple(reader.reference(e) for e in ids)
        result.append(proposal(cid,vals,BindingOrigin.LEGACY,**kw))
    for intent,source in sources.items():
        start=len(result)
        try:
            if intent=="LuxeUtilityQuery":
                b=utility_extract(source)
                for k in ("j","l"):
                    raw={r:b.refs["e."+k+"."+r].entity_id for r in E_METRICS if r!="history"}
                    raw["history"]=b.refs["h."+k].entity_id
                    add("utility.e."+k,raw,name=b.labels[k])
                raw={r:b.refs["g."+r].entity_id for r in G_METRICS if r!="history"}
                raw["history"]=b.refs["h.g"].entity_id
                add("utility.g",raw)
                add("utility.w",{k:b.refs["w."+k].entity_id for k in ("balance","bill")})
                continue
            if intent not in ("LuxeLightQuery","LuxeApplianceQuery","LuxeHomeQuery"):continue
            d=extract(source,intent)
            if d is None:raise ValueError("Unverified legacy template")
            if intent=="LuxeLightQuery":
                seen=set()
                for eid,label,scope in light_key(d):
                    matches=[k for k,aliases in FIXTURE_ALIASES.items() if norm(label) in {norm(a) for a in aliases} and SCOPES[LIGHT_ROOMS[k]]==scope]
                    if len(matches)!=1:
                        issues.append("legacy_light_role_unresolved")
                        continue
                    k=matches[0]
                    if k in seen:raise ValueError("Ambiguous legacy fixture")
                    seen.add(k)
                    add("lights."+k,{"light":eid},name=label,options=(("scope",scope),))
            elif intent=="LuxeApplianceQuery":
                for k,name,rows in appliance_key(d):add("appliance."+k,dict(rows),name=name)
            else:
                home.build(d,reader)
                for n,ids in d["family"].items():add("home.family."+n,{"tracker":ids},options=(("presence_policy","wifi_any"),))
                for n,row in d["climate"].items():add("home.environment."+n,row)
                for n,row in d["rooms"].items():add("home.presence."+n,{k:v for k,v in row.items() if k!="kind"},options=(("sensor_kind",row["kind"]),))
                for n,e in d["batteries"].items():add("home.battery."+n,{"battery":e})
                for n,e in d["water"].items():add("home.water."+n,{"moisture":e})
                for n,e in d["curtains"].items():add("home.curtain."+n,{"cover":e})
                add("home.lock",{"lock":d["lock"],"event":d["lockevent"]})
                add("home.lid",{"contact":d["lid"]},options=(("invert_contact",True),))
                for k,r in (("heater","main"),("protector","fault"),("gasdebt","debt")):add("home."+k,{r:d[k]})
                for n,k in HOME_LIGHT_KEYS:add("home.light."+k,{"light":d["lights"][n]})
                for k,row in d["app"].items():add("home.appliance."+k,row)
                electric=[(n,e) for n,e in d["utility"].items() if n not in ("燃气费","水费")]
                add("home.utility",{"e1":electric[0][1],"e2":electric[1][1],"g":d["utility"]["燃气费"],"w":d["utility"]["水费"]},
                    options=(("e1_label",electric[0][0]),("e2_label",electric[1][0])))
        except Exception:
            del result[start:]
            issues.append("provider_legacy_schema_invalid")
    return tuple(result),tuple(issues)

# Exact aliases for existing semantic targets, not a substring classifier.
# An unspecified bedroom or living room is not inferred to be a different room.
AREA_ALIASES={
    "客厅":("living room","lounge"),"餐厅":("dining room",),
    "主卧":("主卧室","master bedroom","primary bedroom"),
    "次卧":("次卧室","secondary bedroom","second bedroom"),
    "儿童房":("儿童卧室","kids room","children's room","child bedroom"),
    "玄关":("entryway","entrance","foyer"),"过道":("走廊","hallway","corridor"),
    "厨房":("kitchen",),"卫生间":("浴室","bathroom"),"阳台":("balcony",),
    "客餐厅":("客厅餐厅","living dining room","living and dining room"),
}
SHORT_FIXTURE_ALIASES={
    "living_ceiling":("吸顶灯","主灯","ceiling light","main light"),
    "living_spot":("射灯","spotlight","spot light"),
    "living_strip":("灯带","light strip","led strip"),
    "dining_fan":("风扇灯","fan light","ceiling fan light"),
    "dining_strip":("餐边柜灯","餐边柜灯带","sideboard light","sideboard light strip"),
    "master_ceiling":("吸顶灯","主灯","ceiling light","main light"),
    "secondary_ceiling":("吸顶灯","主灯","ceiling light","main light"),
    "child_ceiling":("吸顶灯","主灯","ceiling light","main light"),
    "entry_downlight":("筒灯","downlight"),
    "shoe_strip":("鞋柜灯","鞋柜灯带","shoe cabinet light"),
    "hall_downlight":("筒灯","downlight"),
    "kitchen_downlight":("筒灯","downlight"),
    "bath_panel":("平板灯","panel light"),
    "bath_heater":("浴霸灯","bath heater light"),
    "airer":("晾衣机灯","晾衣架灯","airer light","drying rack light","balcony light"),
}
APP_METADATA_ALIASES={
    "m":("空调","air conditioner","ac","master bedroom air conditioner"),
    "s":("空调","air conditioner","ac","secondary bedroom air conditioner"),
    "f":("风扇","fan","ceiling fan","dining room fan"),
}

def canonical_area(name):
    value=norm(name)
    matches=[room for room,aliases in AREA_ALIASES.items()
             if value in {norm(room),*(norm(a) for a in aliases)}]
    return matches[0] if len(matches)==1 else None

def _metadata(inventory):
    area={a.id:canonical_area(a.name) for a in inventory.areas}
    es=[e for e in inventory.entities if not (e.disabled or e.hidden or e.category=="config") and e.ref.registry_id is not None]
    matches=defaultdict(list)
    def put(cid,values,**kw):
        matches[cid].append(proposal(cid,values,BindingOrigin.METADATA,**kw))
    for k,aliases in FIXTURE_ALIASES.items():
        names={norm(s) for s in (*aliases,*SHORT_FIXTURE_ALIASES[k])}
        for e in es:
            if e.domain=="light" and e.platform!="group" and e.category!="diagnostic" and area.get(e.area_id)==LIGHT_ROOMS[k] and norm(e.name) in names:
                for cid in ("lights."+k,"home.light."+k):put(cid,{"light":(e.ref,)},options=(("scope",SCOPES[LIGHT_ROOMS[k]]),))
    for n in home.CLIMATE:
        devices=defaultdict(lambda:defaultdict(list))
        for e in es:
            if e.domain!="sensor" or e.category=="diagnostic" or area.get(e.area_id)!=n or not e.device_id:continue
            if e.device_class=="temperature" and e.unit in ("°C","℃"):devices[e.device_id]["temp"].append(e.ref)
            if e.device_class=="humidity" and e.unit=="%":devices[e.device_id]["hum"].append(e.ref)
        for roles in devices.values():
            if set(roles)=={"temp","hum"} and all(len(v)==1 for v in roles.values()):put("home.environment."+n,{k:tuple(v) for k,v in roles.items()})
        for e in es:
            if e.domain=="cover" and e.device_class in ("curtain","blind","shade") and area.get(e.area_id)==n and e.category!="diagnostic":
                put("home.curtain."+n,{"cover":(e.ref,)})
    for k,room,domain in (("m","主卧","climate"),("s","次卧","climate"),("f","餐厅","fan")):
        for e in es:
            if e.domain==domain and e.category!="diagnostic" and area.get(e.area_id)==room and norm(e.name) in {norm(a) for a in (APP_NAMES[k],*APP_METADATA_ALIASES[k])}:
                for cid in ("appliance."+k,"home.appliance."+k):put(cid,{"main":(e.ref,)})
    for n in home.BATTERIES:
        for e in es:
            if e.domain=="sensor" and e.device_class=="battery" and e.unit=="%" and norm(e.name)==norm(n):put("home.battery."+n,{"battery":(e.ref,)})
    return matches

def discover_provider_roles(inventory,*,legacy_sources=None,adapters=(),adapter_targets=()):
    """No automatic winner. Exact adapter rule still requires semantic target."""
    legacy,issues=_legacy(legacy_sources or {},inventory)
    matches=_metadata(inventory)
    issues=list(issues)
    routes=defaultdict(set)
    for aid,cid in adapter_targets:
        if cid not in GROUPS:raise ValueError("Unknown adapter target")
        routes[aid].add(cid)
    for b in adapters:
        if b.origin!=BindingOrigin.ADAPTER:raise ValueError("Unverified adapter proposal")
        for cid in routes.get(b.adapter_id,()):
            try:matches[cid].append(proposal(cid,{r.role:r.entities for r in b.roles},BindingOrigin.ADAPTER))
            except ValueError:issues.append("provider_adapter_role_invalid")
    for b in legacy:matches[b.target.id.removeprefix("native:")].append(b)
    out=[];ambiguous=[];empty=[]
    for cid in GROUPS:
        candidates=tuple(dict.fromkeys(matches.get(cid,())))
        if not any(b.roles for b in candidates):empty.append(cid)
        signatures={tuple((r.role,tuple(e.identity for e in r.entities)) for r in b.roles) for b in candidates}
        if len(signatures)>1:ambiguous.append(cid)
        out.extend(candidates)
    return RolePreview(tuple(out),tuple(issues),tuple(empty),tuple(ambiguous))

# Populate only from verified manufacturer/model/platform/translation-key
# evidence. No synthetic test rule or guessed private device is shipped.
VERIFIED_PROVIDER_RULES=()
VERIFIED_PROVIDER_ROUTES=()

def discover_configured_roles(inventory,*,legacy_sources=None,rules=None,routes=None):
    """Production editor entry: metadata + exact verified adapters, review only."""
    rules=VERIFIED_PROVIDER_RULES if rules is None else rules
    routes=VERIFIED_PROVIDER_ROUTES if routes is None else routes
    if any(r.auto_confirm for r in rules):
        raise ValueError("Provider adapters must require explicit confirmation")
    known={r.id for r in rules}
    if any(aid not in known or cid not in GROUPS for aid,cid in routes):
        raise ValueError("Unknown provider adapter route")
    if set(aid for aid,_ in routes)!=known:
        raise ValueError("Every provider adapter needs an explicit route")
    bindings,issues=discover_adapters(inventory,rules)
    # Never surface unregistered, hidden, disabled or configuration entities
    # as vendor-confirmed candidates. Retain legitimate battery diagnostics.
    refs={e.ref for e in inventory.entities if e.ref.registry_id and not e.disabled
          and not e.hidden and e.category!="config"
          and (e.category!="diagnostic" or (e.domain=="sensor" and e.device_class=="battery"))}
    reviewed=tuple(b for b in bindings if all(e in refs for r in b.roles for e in r.entities))
    if len(reviewed)!=len(bindings):
        issues=(*issues,"provider_adapter_entity_invalid")
    preview=discover_provider_roles(inventory,legacy_sources=legacy_sources,
        adapters=reviewed,adapter_targets=routes)
    return replace(preview,issues=(*preview.issues,*issues))

def inspect_binding(binding,inventory):
    if binding.target.id.removeprefix("native:") not in GROUPS:raise ValueError("Unknown provider binding")
    resolver=IdentityResolver(inventory)
    return tuple((r.role,tuple(resolver.resolve(e) for e in r.entities)) for r in binding.roles)
