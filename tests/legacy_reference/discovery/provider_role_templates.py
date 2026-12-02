"""Archived template-derived role proposals; synthetic test imports only."""
from collections import defaultdict
from ..binding_extractor import extract
from ..core.bindings import BindingOrigin,EntityRef
from ..registered_recognition import FIXTURE_ALIASES
from ..providers.appliances.provider import source_key as appliance_key
from ..providers.lights.contract import source_key as light_key
from ..providers.home import bindings as home
from ..providers.utilities.utility_templates import extract as utility_extract
from .provider_roles import GROUPS,RolePreview,proposal,norm,_metadata,SCOPES,LIGHT_ROOMS,HOME_LIGHT_KEYS,E_METRICS,G_METRICS

class _Refs:
    def __init__(self,inventory):
        self.entries={e.ref.entity_id:e for e in inventory.entities}
    def reference(self,eid):
        raw=EntityRef(eid)
        info=self.entries.get(eid)
        return info.ref if info else raw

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

