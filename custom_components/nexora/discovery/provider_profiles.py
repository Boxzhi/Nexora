"""Immutable identity-bound provider profiles from explicit binding decisions.

No YAML, template rendering, device services or automatic binding.
Stage 8.9/8.10 will connect these profiles to the production Agent.
"""
from dataclasses import dataclass
from ..reply_format import COVERAGE_NOTE
from types import MappingProxyType
from collections.abc import Mapping
from pathlib import Path
import json
from ..core.bindings import BindingSnapshot,BindingDisposition,BindingOrigin
from ..providers.appliances.contract import APP_FIELDS
from ..capability import DIM
from ..providers.lights.contract import build_profile as light_profile
from ..providers.appliances.provider import build_bindings as appliance_profile
from ..providers.home import bindings as hb
from ..providers.home.contract import Request as HomeRequest
from ..providers.home.provider import select as home_select
from ..providers.utilities.bindings import Bindings as UtilityBindings
from ..providers.utilities.metrics import ELECTRIC,GAS
from ..providers.utilities.contract import Request as UtilityRequest
from ..providers.utilities.history_sources import SourceConfig
from ..providers.utilities.provider import select as utility_select,direct_history_role
from .provider_roles import GROUPS,HOME_LIGHT_KEYS,LIGHT_ROOMS,SCOPES,E_METRICS,G_METRICS
from .provider_editor import cid_for,options_for,check_collisions
from .resolver import IdentityResolver,ResolutionStatus
from .openings import is_opening_binding,validate_opening_snapshot,legacy_opening_refs

@dataclass(frozen=True,slots=True)
class Role:
    configured:bool
    refs:tuple=()
    statuses:tuple=()
    modes:frozenset|None=None

    @property
    def pending(self):
        return any(s in (ResolutionStatus.MISSING,ResolutionStatus.TEMPORARY) for s in self.statuses)
    @property
    def ready(self):
        return any(s==ResolutionStatus.READY for s in self.statuses)
    @property
    def eligible(self):
        return bool(self.refs) or self.pending

EMPTY=Role(False)

class _Reader:
    """Use the exact stable references, never bind a recycled entity name."""
    def __init__(self,refs):
        self.refs={}
        for ref in refs:
            if ref.entity_id in self.refs and self.refs[ref.entity_id]!=ref:
                raise ValueError("Conflicting provider identity")
            self.refs[ref.entity_id]=ref
    def reference(self,eid):
        return self.refs[eid]

def _freeze(value):
    if isinstance(value,dict):
        return MappingProxyType({k:_freeze(v) for k,v in value.items()})
    if isinstance(value,(list,tuple)):
        return tuple(_freeze(v) for v in value)
    return value

@dataclass(frozen=True,slots=True)
class Profiles:
    revision:int
    groups:Mapping
    roles:Mapping
    lights:object
    light_targets:Mapping
    appliances:BindingSnapshot
    home:hb.Bindings
    utilities:UtilityBindings
    home_requirements:Mapping
    history_config:SourceConfig|None=None

def _home_shape(one,many,options):
    d={}
    d["family"]={n:many("home.family."+n,"tracker") for n in hb.FAMILY}
    d["climate"]={n:{r:one("home.environment."+n,r) for r in ("temp","hum")} for n in hb.CLIMATE}
    d["rooms"]={n:{"kind":options("home.presence."+n).get("sensor_kind"),
                    **{r:one("home.presence."+n,r) for r in ("presence","lux","present","absent")}} for n in hb.ROOMS}
    for key,prefix,names,role in (("batteries","battery",hb.BATTERIES,"battery"),("water","water",("厨房","阳台"),"moisture"),
        ("curtains","curtain",hb.CLIMATE,"cover")):
        d[key]={n:one("home."+prefix+"."+n,role) for n in names}
    d["lights"]={n:one("home.light."+k,"light") for n,k in HOME_LIGHT_KEYS}
    d["app"]={k:{r:one("home.appliance."+k,r) for r in roles} for k,roles in hb.APP.items()}
    d["phases"]=hb.PHASES
    for key,cid,role in (("lock","home.lock","lock"),("lockevent","home.lock","event"),("lid","home.lid","contact"),("lid_event","home.lid","lid_event"),
                          ("heater","home.heater","main"),("protector","home.protector","fault"),("gasdebt","home.gasdebt","debt")):
        d[key]=one(cid,role)
    o=options("home.utility")
    labels=(o.get("e1_label","主账户电费"),o.get("e2_label","第二账户电费"),"燃气费","水费")
    if len(set(labels))!=4:
        raise ValueError("Overlapping Home account labels")
    d["utility"]={n:one("home.utility",r) for n,r in zip(labels,("e1","e2","g","w"))}
    return d

def project(snapshot,inventory,*,previous=None,history_config=None,dynamic_openings=False):
    if history_config is not None and not isinstance(history_config,SourceConfig):
        raise ValueError("Invalid source configuration")
    if not isinstance(snapshot,BindingSnapshot):
        raise ValueError("Invalid provider snapshot")
    check_collisions(snapshot.bindings,inventory)
    resolver=IdentityResolver(inventory)
    info={e.ref.identity:e for e in inventory.entities}
    groups={}
    roles={}
    for b in snapshot.bindings:
        if not b.target.id.startswith("native:"):
            continue
        cid=cid_for(b)
        if b.disposition!=BindingDisposition.ACTIVE or b.origin not in (BindingOrigin.MANUAL,BindingOrigin.CONFIRMED):
            continue
        spec=GROUPS[cid]
        opts=options_for(cid,dict(b.options),{r.role:r.entities for r in b.roles})
        groups[cid]=(b.name,MappingProxyType(dict(opts)))
        for r in b.roles:
            domain=dict(spec.domains).get(r.role)
            if (domain is None or len(r.entities)>(32 if r.role in spec.multiple else 1)
                or any(e.attribute is not None or e.entity_id.split(".")[0] not in domain.split("|") for e in r.entities)):
                raise ValueError("Invalid persisted role")
            refs=[];statuses=[];modes=None
            for ref in r.entities:
                result=resolver.resolve(ref)
                resolved=result.resolved
                if resolved and (ref.identity!=resolved.identity or resolved.entity_id.split(".")[0] not in domain.split("|")):
                    resolved=None
                    statuses.append(ResolutionStatus.MISSING)
                else:
                    statuses.append(result.status)
                if resolved:
                    refs.append(resolved)
                    modes=info[resolved.identity].color_modes
                    if modes is None and previous is not None and resolved.entity_id.startswith("light."):
                        prior=previous.roles.get((cid,r.role),EMPTY)
                        if any(e.identity==resolved.identity for e in prior.refs):
                            modes=prior.modes
            roles[cid,r.role]=Role(True,tuple(refs),tuple(statuses),modes)

    def get(cid,r):
        return roles.get((cid,r),EMPTY)
    def opts(cid):
        return groups.get(cid,("",{}))[1]
    def one(cid,r):
        refs=get(cid,r).refs
        return refs[0].entity_id if refs else None
    def many(cid,r):
        role=get(cid,r)
        return tuple(e.entity_id for e in role.refs)+(None,)*(len(role.statuses)-len(role.refs))

    # Dynamic opening identities are separate from the fixed capability groups.
    # Resolve only confirmed roles, retaining missing targets as unknown rows.
    validate_opening_snapshot(snapshot)
    blocked=legacy_opening_refs(snapshot)
    opening_rows={}
    area_names={a.id:a.name for a in inventory.areas}
    for b in snapshot.bindings:
        if not is_opening_binding(b) or b.disposition!=BindingDisposition.ACTIVE:
            continue
        kind=b.kind.removeprefix("opening.")
        primary="cover" if kind=="curtain" else "contact"
        ref=b.entities_for(primary)[0]
        if ref.identity in blocked:
            raise ValueError("Duplicate legacy and dynamic opening source")
        opening_opts=dict(b.options)
        row={"name":b.name,"kind":kind,"area_id":b.area_id,
             "purpose":opening_opts.get("purpose"),"custom_purpose":opening_opts.get("custom_purpose"),
             "open_value":opening_opts.get("open_value"),"closed_value":opening_opts.get("closed_value"),
             "include_overview":opening_opts["include_overview"],"include_safety":opening_opts["include_safety"],
             "legacy_target":opening_opts.get("legacy_target"),"event_strategy":opening_opts.get("event_strategy")}
        cid=b.target.id
        for role in b.roles:
            ref=role.entities[0]
            result=resolver.resolve(ref)
            resolved=result.resolved
            if resolved and (resolved.identity!=ref.identity or
                    resolved.entity_id.partition(".")[0]!=ref.entity_id.partition(".")[0]):
                resolved=None
            roles[cid,role.role]=Role(True,(resolved,) if resolved else (),
                (result.status if resolved or result.status==ResolutionStatus.DISABLED else ResolutionStatus.MISSING,))
            row[role.role]=resolved.entity_id if resolved else None
            if role.role==primary and resolved:
                row["area_id"]=info[resolved.identity].area_id
        row["area_name"]=area_names.get(row["area_id"])
        opening_rows[cid]=row
    reader=_Reader(ref for role in roles.values() for ref in role.refs)
    rows=[];targets={}
    for k in LIGHT_ROOMS:
        cid="lights."+k
        eid=one(cid,"light")
        if eid:
            rows.append((eid,groups[cid][0],SCOPES[LIGHT_ROOMS[k]]))
            targets["lights.fixtures."+k]=eid
    lights=light_profile(tuple(rows),reader) if rows else None
    apps=[]
    for cid,(name,_) in sorted(groups.items()):
        if cid.startswith("appliance."):
            ids=tuple((r,one(cid,r)) for r,_ in GROUPS[cid].domains if one(cid,r))
            if ids:
                apps.append((cid.split(".")[-1],name,ids))
    appliances=appliance_profile(tuple(apps),reader)

    hd=_home_shape(one,many,opts)
    home_refs={}
    def collect(value):
        if isinstance(value,dict):
            for v in value.values():collect(v)
        elif isinstance(value,(tuple,list)):
            for v in value:collect(v)
        elif isinstance(value,str) and value in reader.refs:
            home_refs[value]=reader.refs[value]
    collect(hd)
    # Names are presentation metadata, not entity references or room IDs.
    hd["curtain_names"]={n:groups.get("home.curtain."+n,(n+"窗帘",{}))[0] for n in hb.CLIMATE}
    hd["openings"]=opening_rows
    hd["dynamic_openings"]=dynamic_openings
    hd["legacy_opening_groups"]=tuple(cid for cid in groups if cid.startswith("home.curtain.") or cid=="home.lid")
    # Keep fixed aliases operational for already migrated records. Do not
    # replace unrelated legacy bindings or synthesize new room identities.
    for row in opening_rows.values():
        legacy=row["legacy_target"]
        if row["kind"]=="curtain" and legacy:
            n=legacy.removeprefix("home.curtain.")
            hd["curtains"][n]=row.get("cover")
            hd["curtain_names"][n]=row["name"]
        elif legacy=="home.lid":
            hd["lid"]=row.get("contact")
            hd["lid_event"]=row.get("lid_event")
        for key in ("cover","contact","lid_event"):
            eid=row.get(key)
            if eid is not None:
                home_refs[eid]=reader.refs[eid]
    home=hb.Bindings(_freeze(hd),MappingProxyType(home_refs))
    symbolic=_freeze(_home_shape(lambda c,r:(c,r),lambda c,r:((c,r),),opts))

    urefs={}
    labels={}
    for p in ("j","l"):
        cid="utility.e."+p
        label=groups.get(cid,("主账户" if p=="j" else "第二账户",{}))[0]
        labels[p]=label.removesuffix("电费") or label
        for r in E_METRICS:
            role=get(cid,r)
            if role.refs:urefs["h."+p if r=="history" else "e."+p+"."+r]=role.refs[0]
    for r in G_METRICS:
        role=get("utility.g",r)
        if role.refs:urefs["h.g" if r=="history" else "g."+r]=role.refs[0]
    for r in ("balance","bill"):
        role=get("utility.w",r)
        if role.refs:urefs["w."+r]=role.refs[0]
    if history_config is not None:
        # In independent mode never fall back to cache entities.
        urefs={k:v for k,v in urefs.items() if not k.startswith("h.")}
    utilities=UtilityBindings(MappingProxyType(labels),MappingProxyType(urefs),ELECTRIC,GAS,partial=True)
    return Profiles(snapshot.revision,MappingProxyType(groups),MappingProxyType(roles),lights,
                    MappingProxyType(targets),appliances,home,utilities,symbolic,history_config)

@dataclass(frozen=True,slots=True)
class Assessment:
    status:str
    reason:str
    partial:bool=False
    readable:bool=False

def _assess(p,keys,*,all_required=False):
    keys=tuple(dict.fromkeys(keys))
    values=[p.roles.get(k,EMPTY) for k in keys]
    selected=[r for r in values if r.eligible]
    if not selected or (all_required and len(selected)!=len(values)):
        return Assessment("hidden","not_configured")
    partial=len(selected)!=len(values) or any(r.pending or not r.ready for r in selected)
    readable=all(r.refs for r in values) if all_required else any(r.refs for r in selected)
    ready=all(r.ready for r in values) if all_required else any(r.ready for r in selected)
    return Assessment("visible" if ready else "temporary",
                      "configured" if not partial else "partial_or_unavailable",partial,readable)

def opening_assessment(p,keys):
    if not keys:
        return Assessment("hidden","not_configured")
    # Missing and disabled confirmed targets must still be reportable as
    # unknown. Read only identities which resolved; never query recycled IDs.
    ready=any(p.roles.get(key,EMPTY).ready for key in keys)
    return Assessment("visible" if ready else "temporary",
                      "configured" if ready else "partial_or_unavailable",False,True)

def _utility_key(role):
    if role.startswith("h."):
        p=role[2:]
        return ("utility.g" if p=="g" else "utility.e."+p,"history")
    prefix,_,r=role.rpartition(".")
    return ("utility."+prefix,r)

def assess(p,cap):
    """Evaluate a registered capability; caller validates catalog identity."""
    slots=cap["slots"];intent=cap["intent"]
    if intent=="LuxeLightQuery":
        metric=slots["light_query"]
        if cap.get("native_slots"):
            cid="lights."+cap["category"].split(".")[-1]
            role=p.roles.get((cid,"light"),EMPTY)
            if role.modes and ((metric=="brightness" and not role.modes&DIM) or
                              (metric=="temperature" and "color_temp" not in role.modes)):
                return Assessment("hidden","unsupported_light_feature")
            return _assess(p,((cid,"light"),))
        scope=slots["luxe_light_scope"]
        return _assess(p,tuple(("lights."+k,"light") for k,room in LIGHT_ROOMS.items() if scope=="all" or SCOPES[room]==scope))
    if intent=="LuxeApplianceQuery":
        d,q=slots["luxe_appliance_device"],slots["luxe_appliance_query"]
        if d=="ac":
            return _assess(p,(("appliance.m","main"),("appliance.s","main")),all_required=True)
        roles=("main",) if d in ("m","s") else APP_FIELDS[d].get(q,(q,))
        # Gate by the primary data source and required state semantics. A
        # washer's program/door cannot be inferred from power alone.
        cid="appliance."+d
        if d=="w" and q not in ("totalwater","totalenergy","cycles","power"):
            if q=="status":
                return _assess(p,((cid,"power"),))
            required=("power",*roles)
            if q=="remaining":
                required+=("phase","cycle","mode")
            if q in ("rinse","water","energy"):
                required+=("phase","cycle","mode")
            if q=="fault":
                primary=_assess(p,((cid,"power"),),all_required=True)
                if primary.status!="visible":
                    return primary
                return _assess(p,((cid,"message"),(cid,"phase")))
            return _assess(p,tuple((cid,r) for r in required),all_required=True)
        if d=="b":
            extra={"heatlevel":"heat","ventlevel":"vent","blowlevel":"blow","target":"heat",
                   "steriletime":"sterilize","lightremain":"lighttimer","heatremain":"heattimer"}.get(q)
            if extra:
                return _assess(p,((cid,q),(cid,extra)),all_required=True)
        return _assess(p,tuple((cid,r) for r in roles))
    if intent=="LuxeHomeQuery":
        q,t=slots["luxe_home_query"],slots["luxe_home_target"]
        dynamic=p.home.data.get("openings",{})
        if q=="windows":
            keys=tuple((key,"contact") for key,row in dynamic.items() if row["purpose"]=="window")
            return opening_assessment(p,keys)
        if q=="curtains" and (p.home.data.get("dynamic_openings") or any(row["kind"]=="curtain" for row in dynamic.values())):
            keys=tuple((key,"cover") for key,row in dynamic.items() if row["kind"]=="curtain")
            keys+=tuple((cid,"cover") for cid in p.groups if cid.startswith("home.curtain."))
            return opening_assessment(p,keys)
        if q in ("curtain","curtain_pos","lid"):
            legacy="home.lid" if q=="lid" else "home.curtain."+t
            keys=tuple((key,"contact" if q=="lid" else "cover") for key,row in dynamic.items()
                       if row["legacy_target"]==legacy)
            if keys:
                return opening_assessment(p,keys)
        if q.startswith("duration"):
            kind=p.home_requirements["rooms"][t]["kind"]
            if kind=="es5":
                return Assessment("hidden","unsupported_duration")
            if kind not in ("es3","radar"):
                return Assessment("hidden","not_configured")
            cid="home.presence."+t
            if q=="duration":
                for keys in (((cid,"presence"),),((cid,"present"),(cid,"absent"))):
                    result=_assess(p,keys)
                    if result.status=="hidden":
                        return result
                return _assess(p,((cid,"presence"),(cid,"present"),(cid,"absent")))
            return _assess(p,((cid,"presence"),(cid,"present" if q=="duration_present" else "absent")),all_required=True)
        _,keys=home_select(HomeRequest(q,t),p.home_requirements)
        # The event is an optional alternative, not an additional required role.
        if q=="lid":
            keys=tuple(k for k in keys if p.roles.get(k,EMPTY).eligible)
        elif q=="overview" and not p.roles.get(("home.lid","lid_event"),EMPTY).eligible:
            keys=tuple(k for k in keys if k!=("home.lid","lid_event"))
        if q in ("overview","safety","alerts"):
            chosen=tuple((key,role) for key,row in dynamic.items()
                         if row["include_safety"] or (q=="overview" and row["include_overview"])
                         for role in ("cover","contact","lid_event") if role in row)
            if chosen:
                result=_assess(p,(*keys,*chosen))
                if not result.readable:
                    # Confirmed missing devices are still reportable as unknown.
                    return Assessment("temporary","partial_or_unavailable",True,True)
                return result
        return _assess(p,keys)
    if intent=="LuxeUtilityQuery":
        req=UtilityRequest(slots["utility_kind"],slots["utility_metric"],slots["luxe_utility_property"],slots.get("utility_period",""))
        role=direct_history_role(req) if p.history_config is not None else None
        if role is not None:
            # Configuration is evidence of a queryable source, not a claim
            # that the database is online. No database I/O while rendering menus.
            return Assessment("visible","source_configured",False,True) if p.history_config.configured(role) else Assessment("hidden","source_unconfigured")
        _,roles=utility_select(req,p.utilities)
        keys=tuple(_utility_key(r) for r in roles)
        if req.kind=="all" or req.metric=="update" and req.kind=="w":
            return _assess(p,keys)
        if req.kind=="g" and req.metric=="tier":
            return _assess(p,keys,all_required=True)
        primary=_assess(p,keys[:1])
        return primary if primary.status!="visible" else _assess(p,keys)
    raise ValueError("Not a built-in provider capability")

def catalog():
    """Trusted catalog input for the standalone availability view."""
    root=Path(__file__).parents[1]/"catalogs"
    result={}
    for module,count in (("lights",144),("appliance",78),("utility",136),("home",85)):
        rows=json.loads((root/(module+".json")).read_text(encoding="utf-8"))["capabilities"]
        if len(rows)!=count:
            raise ValueError("Provider catalog count changed")
        for cap in rows:
            cid=cap["id"]
            if cid in result or cap.get("read_only") is not True:
                raise ValueError("Invalid provider catalog")
            result[cid]=_freeze(cap)
    if len(result)!=443:
        raise ValueError("Invalid registered count")
    return MappingProxyType(result)

def availability(p,contracts):
    return MappingProxyType({cid:assess(p,cap) for cid,cap in contracts.items()})

def coverage_note(assessment):
    """The independent route must preserve this limitation in composed replies."""
    if assessment.status=="hidden":
        return "该查询未配置或不受支持。"
    if not assessment.readable:
        return "已配置的设备当前无法解析，数据不可用。"
    if assessment.partial:
        return COVERAGE_NOTE
    return ""
