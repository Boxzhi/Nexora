"""Local, static migration of known YAML bindings. Never render templates.

Inputs are loaded by the HA integration locally, never included in the repository.
Every result is a candidate pending reconciliation; no provider execution here.
"""
from dataclasses import dataclass
from collections.abc import Mapping
import re

from jinja2 import Environment, nodes
from ..binding_extractor import extract, _literal, MAX_SOURCE
from ..core.bindings import (BindingOrigin, BindingDisposition, DeviceBinding, EntityRef, RoleBinding)
from ..core.targets import TargetKind, TargetRef
from .classifier import target_for
from .scanner import Inventory

APP_KINDS={"w":"washer","m":"climate","s":"climate","b":"bathroom_heater",
           "a":"clothes_airer","f":"fan","p":"water_purifier"}

@dataclass(frozen=True, slots=True)
class ImportResult:
    bindings: tuple[DeviceBinding,...]
    issues: tuple[str,...]


class _Importer:
    def __init__(self,inventory):
        self.entities={e.ref.entity_id:e for e in inventory.entities}
        self.bindings=[]
        self.issues=[]

    def ref(self,eid):
        raw=EntityRef(eid)
        info=self.entities.get(eid)
        if info is None:
            self.issues.append("legacy_entity_missing")
            return raw
        if info.disabled or info.hidden:
            self.issues.append("legacy_entity_disabled_or_hidden")
        return info.ref

    def roles(self,values):
        result=[]
        for role,raw in values.items():
            if raw is None or raw=="" or raw==[] or raw==():
                continue
            refs=raw if isinstance(raw,(list,tuple)) else (raw,)
            if not all(type(e) is str for e in refs):
                raise ValueError("Invalid legacy role")
            result.append(RoleBinding(role,tuple(self.ref(e) for e in dict.fromkeys(refs))))
        return tuple(result)

    def add(self,kind,name,adapter,target_kind,stable,values,options=(),same_entity=False):
        roles=self.roles(values)
        refs=tuple(e for r in roles for e in r.entities)
        infos=[self.entities[e.entity_id] for e in refs if e.entity_id in self.entities]
        target=TargetRef(target_kind,stable)
        if same_entity and len(refs)==1 and infos:
            target=target_for(infos[0],target_kind)
        device_ids={e.device_id for e in infos}
        area_ids={e.area_id for e in infos}
        self.bindings.append(DeviceBinding(target,kind,name,adapter,roles,
            BindingOrigin.LEGACY,BindingDisposition.CANDIDATE,
            next(iter(device_ids)) if len(device_ids)==1 else None,
            next(iter(area_ids)) if len(area_ids)==1 else None,options))

    def lights(self,data):
        for eid,row in data.items():
            if not isinstance(row,list) or len(row)!=2 or not all(type(x) is str for x in row):
                raise ValueError("Invalid light row")
            name,scope=row
            self.add("light",name,"ha.light",TargetKind.FIXTURE,"legacy:"+eid,
                     {"light":eid},(("legacy_scope",scope),),same_entity=True)

    def appliances(self,data):
        for key,entry in data.items():
            if key not in APP_KINDS or not isinstance(entry,dict) or not isinstance(entry.get("ids"),dict):
                raise ValueError("Unknown appliance schema")
            self.add(APP_KINDS[key],entry["name"],"legacy."+APP_KINDS[key],
                TargetKind.DEVICE,"legacy:"+key,entry["ids"],(("legacy_key",key),))

    def home(self,data):
        for name,ids in data["family"].items():
            self.add("person",name,"legacy.wifi_presence",TargetKind.PERSON,"legacy:person:"+name,
                     {"tracker":ids},(("presence_policy","wifi_any"),))
        for name,roles in data["climate"].items():
            self.add("environment",name,"legacy.environment",TargetKind.AREA,"legacy:environment:"+name,
                     roles)
        for name,row in data["rooms"].items():
            self.add("room_presence",name,"legacy.room_presence",TargetKind.AREA,"legacy:presence:"+name,
                     {k:v for k,v in row.items() if k!="kind"},(("sensor_kind",row["kind"]),))
        for group,kind,role in (("batteries","battery","battery"),("water","water_leak","moisture"),
                                ("curtains","curtain","cover")):
            for name,eid in data[group].items():
                self.add(kind,name,"legacy."+kind,TargetKind.DEVICE,
                         "legacy:"+group+":"+name,{role:eid},same_entity=True)
        self.add("door_lock","入户门锁","legacy.door_lock",TargetKind.DEVICE,
                 "legacy:door_lock",{"lock":data["lock"],"event":data["lockevent"]})
        self.add("toilet_lid","马桶盖","legacy.toilet_lid",TargetKind.DEVICE,
                 "legacy:toilet_lid",{"contact":data["lid"]},
                 (("invert_contact",True),),same_entity=True)
        self.add("water_heater","燃气热水器","legacy.water_heater",TargetKind.DEVICE,
                 "legacy:water_heater",{"main":data["heater"]},same_entity=True)
        # No window binding: the known legacy window branch is unimplemented.
        # Cross-module lights/appliance/utility maps are not duplicated.

    def utilities(self,source):
        """Extract only the known literal prefix/table shape. Not a full
        fingerprint verification: utility candidates always require confirmation.
        Historical cache mappings are deliberately left to stage 7.
        """
        if not isinstance(source,str) or len(source)>MAX_SOURCE:
            raise ValueError("Invalid utility source")
        tree=Environment().parse(source.strip())
        names=("u","m","p","per","name","suffix","g","w","em","gm")
        # Whitespace-control syntax is optional. Ignore only literal blank
        # output, never expressions or non-blank text in the header.
        statements=[n for n in tree.body if not (
            isinstance(n,nodes.Output) and all(isinstance(v,nodes.TemplateData)
                and not v.data.strip() for v in n.nodes))]
        assignments=statements[:len(names)]
        if len(assignments)!=len(names) or any(not isinstance(a,nodes.Assign)
                or not isinstance(a.target,nodes.Name) or a.target.name!=n
                for n,a in zip(names,assignments)):
            raise ValueError("Unknown utility schema")
        def lookup(node):
            if (not isinstance(node,nodes.Call) or not isinstance(node.node,nodes.Getattr)
                    or node.node.attr!="get" or len(node.args)!=1
                    or not isinstance(node.args[0],nodes.Name) or node.args[0].name!="p"
                    or node.kwargs or node.dyn_args is not None or node.dyn_kwargs is not None):
                raise ValueError("Unknown utility lookup")
            return _literal(node.node.node)
        labels,suffixes=lookup(assignments[4].node),lookup(assignments[5].node)
        g,w,em,gm=(_literal(a.node) for a in assignments[6:])
        if (not isinstance(labels,dict) or not isinstance(suffixes,dict)
                or set(labels)!=set(suffixes) or not set(labels)<={"j","l"} or "j" not in labels):
            raise ValueError("Invalid utility accounts")
        def prefix(v):
            if not isinstance(v,str) or not re.fullmatch(r"sensor\.[a-z0-9_]+_",v):
                raise ValueError("Invalid utility prefix")
            return v
        g,w=prefix(g),prefix(w)
        def table(data,build):
            if not isinstance(data,dict) or not data or len(data)>64:
                raise ValueError("Invalid utility metric table")
            result={}
            for key,row in data.items():
                if not isinstance(row,list) or len(row)!=5 or not all(type(v) is str for v in row):
                    raise ValueError("Invalid utility metric row")
                if not re.fullmatch(r"[a-z0-9_]+",row[1]):
                    raise ValueError("Invalid utility metric ID")
                result[key]=build(row[1])
            return result
        for key,label in labels.items():
            suffix=suffixes[key]
            if not isinstance(suffix,str) or not re.fullmatch(r"[a-z0-9_]+",suffix):
                raise ValueError("Invalid utility suffix")
            self.add("electricity",label,"legacy.electricity",TargetKind.ACCOUNT,
                "legacy:e:"+key,table(em,lambda metric:"sensor."+metric+"_"+suffix),
                (("legacy_account",key),))
        self.add("gas","燃气","legacy.gas",TargetKind.ACCOUNT,"legacy:g:j",
                 table(gm,lambda metric:g+metric),(("legacy_account","j"),))
        self.add("water","水务","legacy.water",TargetKind.ACCOUNT,"legacy:w:j",
                 {"balance":w+"balance","bill":w+"bill"},(("legacy_account","j"),))
        self.issues.append("utility_history_not_imported")

def import_templates(sources: Mapping[str,str],inventory: Inventory) -> ImportResult:
    importer=_Importer(inventory)
    for intent,method in (("LuxeLightQuery","lights"),("LuxeApplianceQuery","appliances"),
                          ("LuxeHomeQuery","home"),("LuxeUtilityQuery","utilities")):
        source=sources.get(intent)
        if source is None:
            continue
        start=len(importer.bindings)
        issue_start=len(importer.issues)
        try:
            data=source if method=="utilities" else extract(source,intent)
            if data is None:
                raise ValueError("Unknown legacy template")
            getattr(importer,method)(data)
        except Exception:
            # All-or-nothing per template; no raw template, ID or exception in report.
            del importer.bindings[start:]
            del importer.issues[issue_start:]
            importer.issues.append("legacy_"+method+"_unrecognized")
    return ImportResult(tuple(importer.bindings),tuple(importer.issues))
