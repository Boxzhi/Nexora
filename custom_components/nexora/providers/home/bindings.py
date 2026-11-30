"""Verify literal Home mapping roles, without evaluating the source template."""
from dataclasses import dataclass
from collections.abc import Mapping
from types import MappingProxyType
from ...core.bindings import EntityRef

FAMILY=("爸爸","妈妈","爷爷","奶奶")
CLIMATE=("主卧","次卧","客餐厅")
ROOMS=("玄关","客厅","阳台","厨房","卫生间")
BATTERIES=("玄关人体传感器","客厅人体传感器","阳台人体传感器","厨房人体传感器","厨房水浸卫士","阳台水浸传感器","马桶盖传感器","主卧温湿度计","次卧温湿度计","客餐厅温湿度计","门锁主电池","门锁猫眼电池")
LIGHTS=("客厅吸顶灯","客厅射灯","客厅灯带","餐厅风扇灯","餐厅灯带","主卧吸顶灯","次卧吸顶灯","儿童房吸顶灯","玄关筒灯","玄关灯带","过道筒灯","厨房筒灯","卫生间平板灯","浴霸灯","晾衣机灯")
APP={
 "w":{"power":"switch","cycle":"binary_sensor","phase":"sensor","mode":"sensor","message":"sensor"},
 "m":{"main":"climate"},"s":{"main":"climate"},
 "b":{"main":"climate","heat":"switch","vent":"switch","blow":"switch","fault":"sensor","sterilize":"sensor"},
 "a":{"main":"cover","final":"event","moving":"event","speed":"sensor","fault":"sensor"},
 "f":{"main":"fan"},"p":{"main":"sensor","fault":"sensor","bits":"sensor","ppc":"sensor","ro":"sensor"}}
SCALARS={"lock":"sensor","lockevent":"event","lid":"sensor","heater":"water_heater","protector":"sensor","gasdebt":"sensor"}
PHASES=("称重","重量提示","洗涤进水","洗涤加热","洗涤","洗涤排水","中间脱水","漂洗进水","漂洗","漂洗排水","最终脱水","烘干","冷却","洗衣程序运行完抖散中","洗衣程序运行完烘干中","护理中","预洗进水","预洗","预洗加热","预洗排水","风干")

@dataclass(frozen=True,slots=True)
class Bindings:
    data:Mapping
    refs:Mapping

def exact(d,keys):
    if type(d) is not dict or set(d)!=set(keys):
        raise ValueError("Invalid Home role structure")
    return d

def build(data,reader):
    exact(data,("family","climate","rooms","batteries","water","curtains","lights","app","phases","utility",*SCALARS))
    refs={}
    def ref(eid,domains):
        if type(eid) is not str or eid.partition(".")[0] not in domains:
            raise ValueError("Invalid Home role domain")
        if eid in refs:
            return eid
        item=reader.reference(eid)
        if not isinstance(item,EntityRef) or item.entity_id!=eid or item.attribute is not None:
            raise ValueError("Invalid Home entity reference")
        if any(r.identity==item.identity for r in refs.values()):
            raise ValueError("Ambiguous Home identity")
        refs[eid]=item
        return eid
    def group(d,keys,domain):
        return MappingProxyType({n:ref(v,(domain,)) for n,v in exact(d,keys).items()})
    out={}
    family={}
    for n,ids in exact(data["family"],FAMILY).items():
        if type(ids) not in (list,tuple) or len(ids)>32 or len(set(ids))!=len(ids):
            raise ValueError("Invalid family tracker list")
        family[n]=tuple(ref(e,("device_tracker","person")) for e in ids)
    all_trackers=[e for ids in family.values() for e in ids]
    if len(set(all_trackers))!=len(all_trackers):
        raise ValueError("Shared family tracker")
    out["family"]=MappingProxyType(family)
    out["climate"]=MappingProxyType({n:group(i,("temp","hum"),"sensor") for n,i in exact(data["climate"],CLIMATE).items()})
    rooms={}
    for n,i in exact(data["rooms"],ROOMS).items():
        exact(i,("kind","presence","lux","present","absent"))
        if i["kind"] not in ("es3","es5","radar"):
            raise ValueError("Unknown occupancy sensor kind")
        rooms[n]=MappingProxyType({"kind":i["kind"],**{k:ref(i[k],("sensor",)) for k in ("presence","lux","present","absent")}})
    out["rooms"]=MappingProxyType(rooms)
    for k,keys,domain in (("batteries",BATTERIES,"sensor"),("water",("厨房","阳台"),"sensor"),("curtains",CLIMATE,"cover"),("lights",LIGHTS,"light")):
        out[k]=group(data[k],keys,domain)
    out["app"]=MappingProxyType({k:MappingProxyType({role:ref(v,(APP[k][role],)) for role,v in exact(i,APP[k]).items()}) for k,i in exact(data["app"],APP).items()})
    phases=data["phases"]
    if type(phases) not in (list,tuple) or set(phases)!=set(PHASES) or len(phases)!=len(PHASES):
        raise ValueError("Unknown washer phase contract")
    out["phases"]=tuple(phases)
    for k,domain in SCALARS.items():
        out[k]=ref(data[k],(domain,))
    utility=data["utility"]
    if (type(utility) is not dict or len(utility)!=4 or not {"燃气费","水费"}<=set(utility)
            or any(type(n) is not str or not n or len(n)>48 or any(c in n for c in "\r\n；：") or (n not in ("燃气费","水费") and not n.endswith("电费")) for n in utility)):
        raise ValueError("Invalid utility account roles")
    out["utility"]=MappingProxyType({n:ref(e,("sensor",)) for n,e in utility.items()})
    if len(set(out["utility"].values()))!=4 or out["gasdebt"] in out["utility"].values():
        raise ValueError("Overlapping utility accounts")
    return Bindings(MappingProxyType(out),MappingProxyType(refs))
