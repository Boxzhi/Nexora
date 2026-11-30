import unittest
from datetime import datetime,timezone
from dataclasses import replace
from test_v100_discovery_scanner import ent,dev,state
from test_v100_dynamic_capabilities import profile
from nexora_menu_test.discovery.classifier import classify_inventory
from nexora_menu_test.discovery.capabilities import generate_lights
from nexora_menu_test.core.targets import TargetRef,TargetKind
from nexora_menu_test.core.bindings import BindingSnapshot
from nexora_menu_test.core.models import QueryRequest
from nexora_menu_test.core.execution import ExecutionContext
from nexora_menu_test.core.quality import DataQuality,QueryStatus
from nexora_menu_test.data_access.entity_reader import EntitySnapshot
from nexora_menu_test.providers.lights import LightsProvider,Scope
from nexora_menu_test.providers.lights.render import render

NOW=datetime(2026,11,30,tzinfo=timezone.utc)
class Reader:
    def __init__(self):
        self.states={}
        self.calls=0
    async def async_read_many(self,refs):
        self.calls+=1
        return tuple(self.states.get(r.identity) for r in refs)

class LightsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        i=profile(15,10)
        self.b=BindingSnapshot(1,classify_inventory(i))
        c=generate_lights(self.b,i)
        self.scopes=tuple(Scope(s.target,"全屋" if s.target.kind==TargetKind.HOME else s.target.id,s.members)
                          for s in c.light_scopes)
        self.p=LightsProvider(self.scopes)
        self.home=next(s for s in self.scopes if s.name=="全屋").target
        self.names={b.target:"灯"+str(n+1) for n,b in enumerate(self.b.bindings)}
        self.names.update({s.target:s.name for s in self.scopes})
        self.fixture=self.b.bindings[0].target
        self.reader=Reader()
        self.ctx=ExecutionContext(self.b,self.reader,None,NOW,12,1,lambda:True,lambda:0)
        for b in self.b.bindings:
            self.set_state(b.target,"off",supported_color_modes=["color_temp"])
    def set_state(self,target,state,**attrs):
        ref=self.b.active(target).entities_for("light")[0]
        self.reader.states[ref.identity]=EntitySnapshot(ref,state,attrs,last_updated=NOW)
    async def query(self,metric,target=None):
        return await self.p.async_query(QueryRequest("lights",target or self.home,metric),self.ctx)
    def speech(self,r):
        return render(r,self.names.__getitem__)
    async def test_dynamic_capabilities_and_total_without_read(self):
        self.assertEqual(len(await self.p.async_capabilities(self.b)),144)
        self.assertEqual(self.speech(await self.query("total")),"全屋共有15组灯具。")
        self.assertEqual(self.reader.calls,0)
    async def test_fixture_state_brightness_kelvin(self):
        t=self.fixture
        self.set_state(t,"on",supported_color_modes=["color_temp"],color_mode="color_temp",
                       brightness=128,color_temp_kelvin=3500,color_temp=250)
        self.assertEqual(self.speech(await self.query("single_state",t)),"灯1当前已开启。")
        self.assertEqual(self.speech(await self.query("brightness",t)),"灯1当前亮度为50%。")
        self.assertEqual(self.speech(await self.query("temperature",t)),"灯1当前色温为3500 K。")
    async def test_mired_and_invalid_numeric(self):
        t=self.fixture
        self.set_state(t,"on",supported_color_modes=["color_temp"],color_mode="color_temp",
                       brightness=True,color_temp_kelvin=False,color_temp=250)
        r=await self.query("brightness",t)
        self.assertEqual(r.observations[-1].quality,DataQuality.INVALID)
        self.assertEqual(self.speech(await self.query("temperature",t)),"灯1当前色温为4000 K。")
        for invalid in (float("nan"),float("inf"),-1,256,"128"):
            self.set_state(t,"on",supported_color_modes=["brightness"],brightness=invalid)
            self.assertEqual((await self.query("brightness",t)).observations[-1].quality,DataQuality.INVALID)
    async def test_support_state_and_mode_priority(self):
        t=self.fixture
        for state,attrs,metric,expected in [
          ("off",{"supported_color_modes":["color_temp"],"brightness":255},"brightness","灯1当前已关闭，无法获取实时亮度。"),
          ("off",{"supported_color_modes":["onoff"]},"brightness","灯1不支持亮度调节。"),
          ("on",{},"temperature","灯1的色温调节能力暂时无法确认。"),
          ("on",{"supported_color_modes":["color_temp"],"color_mode":"hs","color_temp_kelvin":3000},"temperature","灯1当前未处于色温模式，无法获取实时色温。"),
          ("unavailable",{"supported_color_modes":["onoff"]},"brightness","灯1当前不可用，暂时无法确认。"),
          ("unknown",{},"single_state","灯1当前状态未知，暂时无法确认。")]:
            self.set_state(t,state,**attrs)
            self.assertEqual(self.speech(await self.query(metric,t)),expected)
    async def test_aggregate_partial_and_counterexample(self):
        t,u,v=(b.target for b in self.b.bindings[:3])
        self.set_state(t,"on")
        self.set_state(u,"unavailable")
        self.set_state(v,"unknown")
        r=await self.query("all_off")
        self.assertEqual(self.speech(r),"没有，全屋还有1组灯具开启：灯1。另有1组灯具不可用：灯2。另有1组灯具状态未知：灯3。")
        self.assertEqual(r.coverage[0].valid,13)
        self.set_state(t,"off")
        self.assertTrue(self.speech(await self.query("all_off")).startswith("暂时无法确认"))
        self.assertEqual(self.speech(await self.query("offline")),"全屋有1组灯具不可用：灯2。另有1组灯具状态未知：灯3。")
    async def test_missing_entity_not_off(self):
        b=self.b.bindings[0]
        self.reader.states.pop(b.entities_for("light")[0].identity)
        self.assertIn("状态未知",self.speech(await self.query("list_off")))
        self.assertEqual(self.speech(await self.query("single_state",b.target)),"灯1当前状态未知，暂时无法确认。")
    async def test_no_false_empty_or_wrong_scope(self):
        missing=TargetRef(TargetKind.AREA,"missing")
        self.assertEqual((await self.query("all_on",missing)).status,QueryStatus.NOT_CONFIGURED)
        self.assertEqual((await self.query("bogus")).status,QueryStatus.UNSUPPORTED)
        with self.assertRaises(ValueError):
            Scope(missing,"Empty",())
    async def test_wrong_identity_batch_rejected(self):
        a,b=self.b.bindings[:2]
        self.reader.states[a.entities_for("light")[0].identity]=self.reader.states[b.entities_for("light")[0].identity]
        with self.assertRaises(ValueError):
            await self.query("brightness",a.target)
