"""Route fixed Home requests over one role-selected read-only state batch."""
from dataclasses import dataclass
from . import family,access,environment,presence,battery,safety,summary
from .readings import read

@dataclass(frozen=True,slots=True)
class Evaluation:
    speech:str
    readings:object
    presentation:dict|None=None

def family_ids(d):
    return [e for ids in d["family"].values() for e in ids]

def climate_ids(d,keys):
    return [i[k] for i in d["climate"].values() for k in keys]

def app_ids(d,running):
    A=d["app"]
    roles={"w":("power","phase","cycle","mode"),"m":("main",),"s":("main",),
           "b":("heat","vent","blow","sterilize"),"a":("main","final","moving","speed","fault"),
           "p":("main",),"f":("main",)}
    ids=[A[k][role] for k,rs in roles.items() for role in rs]
    if not running:
        ids.append(d["heater"])
    return ids

def alert_ids(d,kind):
    ids=[]
    A=d["app"]
    if kind in ("safety","faults","all"):
        if kind!="faults":
            ids.extend(d["water"].values())
            ids.append(d["lock"])
            ids.extend(row.get(key) for row in access.opening_safety_rows(d)
                       for key in ("contact","lid_event"))
        ids.extend((A["b"]["fault"],A["a"]["fault"],d["protector"],A["p"]["fault"],A["p"]["bits"],
                    A["w"]["power"],A["w"]["phase"],A["w"]["message"]))
    if kind in ("utility","all"):
        ids.extend(d["utility"].values())
        ids.append(d["gasdebt"])
    if kind=="all":
        ids.extend((A["p"]["ppc"],A["p"]["ro"],*d["batteries"].values()))
    return ids

def select(req,d):
    q,t=req.query,req.target
    if q in ("family","family_count"):
        return family,family_ids(d)
    if q=="person":
        return family,d["family"][t]
    if q=="windows" and "openings" in d or q in ("opening_state","opening_position","opening_doors","opening_other","opening_all","windows_open","opening_open"):
        rows=access.opening_selection(req,d)
        return access,tuple(row.get(key) for row in rows for key in ("cover","contact","lid_event"))
    if q in ("lock","door","deadbolt","childlock","windows"):
        return access,(d["lock"],d["lockevent"]) if q=="lock" else (d["lock"],)
    if q in ("curtain","curtain_pos"):
        return access,(d["curtains"][t],)
    if q=="curtains":
        if any(row["kind"]=="curtain" for row in d.get("openings",{}).values()):
            return access,tuple(eid for _,eid in access.dynamic_curtains(d))
        return access,tuple(d["curtains"].values())
    if q=="lid":
        return access,(d["lid"],d["lid_event"]) if "lid_event" in d else (d["lid"],)
    if q=="heater":
        return access,(d[q],)
    if q=="temp" and t=="卫生间":
        return environment,(d["app"]["b"]["main"],)
    if q in ("temp","hum"):
        return environment,(d["climate"][t][q],)
    if q=="room_env":
        return environment,tuple(d["climate"][t].values())
    if q=="env":
        return environment,climate_ids(d,("temp","hum"))
    if q.startswith(("temp_","hum_")):
        return environment,climate_ids(d,(q.split("_")[0],))
    if q in ("presence","lux"):
        return presence,(d["rooms"][t][q],)
    if q.startswith("duration"):
        i=d["rooms"][t]
        return presence,(i["presence"],i["present"],i["absent"])
    if q=="presence_all" or q in ("lux_all","lux_max","lux_min"):
        k="presence" if q=="presence_all" else "lux"
        return presence,tuple(i[k] for i in d["rooms"].values())
    if q=="battery":
        return battery,(d["batteries"][t],)
    if q in ("batteries","battery_low"):
        return battery,tuple(d["batteries"].values())
    if q=="water":
        return safety,(d["water"][t],)
    if q=="water_all":
        return safety,tuple(d["water"].values())
    if q in ("utility","safety","faults","alerts"):
        return safety,alert_ids(d,"all" if q=="alerts" else q)
    if q=="lights":
        return summary,tuple(d["lights"].values())
    if q in ("apps_on","apps_running"):
        return summary,app_ids(d,q=="apps_running")
    if q=="overview":
        return summary,[*family_ids(d),d["lock"],d["lockevent"],*d["lights"].values(),*app_ids(d,True),
                        *climate_ids(d,("temp","hum")),*alert_ids(d,"all"),*access.opening_overview_ids(d)]
    raise ValueError("Unsupported home query")

async def evaluate(req,bindings,reader):
    module,ids=select(req,bindings.data)
    r=await read(reader,bindings,ids)
    speech=module.evaluate(req,bindings.data,r)
    if not isinstance(speech,str) or not speech.strip():
        raise ValueError("Empty Home reply")
    return Evaluation(speech,r,access.curtain_presentation(req,bindings.data,r))

async def evaluate_overview(req,bindings,reader,appliances,*,member_lines=None):
    """One identity-checked snapshot; optional duration roles reuse the washer binding."""
    from types import MappingProxyType
    from .bindings import Bindings
    from .readings import ATTRS
    from ..appliances.provider import ApplianceProvider
    if req.query!="overview":
        raise ValueError("Not an overview request")
    d=bindings.data
    _,ids=select(req,d)
    refs=dict(bindings.refs)
    remaining={}
    washer=ApplianceProvider().binding(appliances,"w")
    # Never combine different washers, stale identities or unbound role guesses.
    if washer is not None and all(
            d["app"]["w"].get(k) in refs and
            washer.entities_for(k)==(refs[d["app"]["w"][k]],)
            for k in ("power","phase","cycle","mode")):
        for role in ("hh","mm"):
            matches=washer.entities_for(role)
            if len(matches)!=1:
                continue
            ref=matches[0]
            if ref.attribute is not None or not ref.entity_id.startswith("sensor."):
                continue
            if any(existing.identity==ref.identity for existing in refs.values()) or ref.entity_id in refs:
                continue
            remaining[role]=ref.entity_id
            refs[ref.entity_id]=ref
        if set(remaining)!={"hh","mm"}:
            remaining={}
    selected=Bindings(d,MappingProxyType(refs))
    r=await read(reader,selected,[*ids,*remaining.values()],attrs=ATTRS|{"temperature"})
    return Evaluation(summary.overview(d,r,remaining,member_lines=member_lines),r)
