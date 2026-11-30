import unittest
from types import SimpleNamespace as NS
import test_menu
from nexora_menu_test.providers.home import bindings as b,contract
from nexora_menu_test.providers.home.readings import read,fmt
from nexora_menu_test.providers.home.family import evaluate
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.data_access.entity_reader import EntitySnapshot

def fixture():
    i=0
    def eid(domain):
        nonlocal i
        i+=1
        return domain+".test_home_"+str(i)
    data={"family":{n:[eid("device_tracker")] if n!="爷爷" else [] for n in b.FAMILY},
          "climate":{n:{k:eid("sensor") for k in ("temp","hum")} for n in b.CLIMATE},
          "rooms":{n:{"kind":kind,**{k:eid("sensor") for k in ("presence","lux","present","absent")}} for n,kind in zip(b.ROOMS,("es3","es5","es3","es5","radar"))},
          "batteries":{n:eid("sensor") for n in b.BATTERIES},
          "water":{n:eid("sensor") for n in ("厨房","阳台")},
          "curtains":{n:eid("cover") for n in b.CLIMATE},
          "lights":{n:eid("light") for n in b.LIGHTS},
          "app":{k:{role:eid(domain) for role,domain in roles.items()} for k,roles in b.APP.items()},
          "phases":list(b.PHASES),"utility":{n:eid("sensor") for n in ("住所A电费","住所B电费","燃气费","水费")},
          **{k:eid(domain) for k,domain in b.SCALARS.items()}}
    return data

class Reader:
    def __init__(self):
        self.values={}
        self.calls=[]
    def reference(self,eid):
        return EntityRef(eid,"reg:"+eid)
    async def async_read_selected(self,refs,attrs):
        self.calls.append((refs,attrs))
        return tuple(EntitySnapshot(r,*self.values.get(r.entity_id,("unknown",{}))) for r in refs)

class HomeFoundation(unittest.IsolatedAsyncioTestCase):
    def test_all_contracts(self):
        rows=contract.registry()
        self.assertEqual(len(rows),85)
        for cid,c in rows.items():
            reply=NS(capability=cid,slots=dict(c["slots"]),sentence=c["sentence"])
            req=contract.request_for(c,reply,rows)
            self.assertEqual(req.query,c["slots"]["luxe_home_query"])
            with self.assertRaises(ValueError):
                contract.request_for(c,NS(capability=cid,slots={**reply.slots,"other":"x"},sentence=reply.sentence),rows)
    def test_mapping_immutable_and_domain_checked(self):
        data=fixture()
        p=b.build(data,Reader())
        orig=p.data["climate"]["主卧"]["temp"]
        data["climate"]["主卧"]["temp"]="sensor.replacement"
        self.assertEqual(p.data["climate"]["主卧"]["temp"],orig)
        data["climate"]["主卧"]["temp"]="switch.invalid"
        with self.assertRaises(ValueError):
            b.build(data,Reader())
    async def test_family_mixed_state_and_missing(self):
        data=fixture()
        data["family"]["爸爸"].append("device_tracker.second")
        reader=Reader()
        reader.values[data["family"]["爸爸"][0]]=("home",{})
        reader.values[data["family"]["妈妈"][0]]=("not_home",{})
        p=b.build(data,reader)
        ids=[e for v in p.data["family"].values() for e in v]
        r=await read(reader,p,ids)
        self.assertEqual(evaluate(contract.Request("family","all"),p.data,r),"家庭Wi-Fi：1位成员的设备已连接：爸爸；1位未连接：妈妈；状态无法确认：奶奶；未配置：爷爷。Wi-Fi仅供在家判断参考。")
        self.assertEqual(evaluate(contract.Request("person","爷爷"),p.data,r),"爷爷：未配置追踪设备。Wi-Fi仅供在家判断参考。")
        self.assertEqual(len(reader.calls),1)
    def test_number_zero_and_invalid(self):
        for v in ("unknown",True,None,"nan","inf",-1):
            self.assertEqual(fmt(v,"% ",0,100),"数据不可用")
        self.assertEqual(fmt(0,"%",0,100),"0%")
