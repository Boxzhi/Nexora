"""Original fingerprint-verified Jinja versus native calculations and Agent scenes."""
import base64
import gzip
import json
import copy
import math
import unittest
from pathlib import Path
from datetime import datetime
from importlib import import_module
from unittest.mock import AsyncMock
from jinja2 import Environment
import test_v100_appliance_bridge as bridge_tests
import test_v053_menu_regression as regression
from test_v100_ha_reader import state
from test_agent import Response

BODY=gzip.decompress(base64.b64decode(
    (Path(__file__).parent/"fixtures"/"v100_legacy_appliance_body.jinja.gz.b64").read_text())).decode()

STATES={
 "w":dict(power="on",cycle="on",phase="洗涤",mode="启动",program="测试程序",door="off",lock="on",
     child="off",hh="1",mm="5",message="无",temp="30",spin="800",rinse="2",detergent="有",
     softener="无",water="12.34",energy="0.15",totalwater="1234",totalenergy="10.25",cycles="123"),
 "m":{"main":"heat"},"s":{"main":"cool"},
 "b":dict(main="auto",light="on",heat="on",blow="on",vent="off",heatlevel="高",ventlevel="低",
     blowlevel="中",fault="No Faults",sterilize="杀菌进行中",steriletime="3",lighttimer="on",
     lightremain="5",heattimer="on",heatremain="6",temp="23.5",target="35"),
 "a":dict(main="open",final="2026-01-01T00:00:00+00:00",moving="2026-01-01T00:01:00+00:00",
     speed="1",upper="5",lower="95",fault="无故障",light="off"),
 "f":dict(main="on",light="on",natural="森林"),
 "p":dict(main="净水中",ppc="14.9",ro="15",ppcd="3",rod="10",fault="0",bits="0",
     tds="12",temp="22",volume="200",duration="10",holiday="off",mode="默认")}
ATTRS={
 "m":{"main":dict(temperature=23.5,current_temperature=19.3,fan_mode="silent",hvac_action="heating",swing_mode="vertical",preset_mode="eco")},
 "s":{"main":dict(temperature=26,current_temperature=25,fan_mode="auto",hvac_action="cooling",swing_mode="both",preset_mode="sleep")},
 "b":{"main":dict(current_temperature=20,preset_mode="干燥")},
 "a":{"final":{"event_type":"最终位置上报","当前位置（事件上报用）":30},"moving":{"event_type":"位置上报","当前位置（事件上报用）":45}},
 "f":{"main":dict(percentage=74,preset_mode="自然风")}}

def profiles():
    yield "active",STATES,ATTRS
    for name,uniform,changes,attrs,empty in (
      ("off",None,{"w":{"power":"off"},"m":{"main":"off"},"s":{"main":"off"},
        "b":dict(main="off",heat="off",vent="off",blow="off",light="off",sterilize="Idle",lighttimer="off",heattimer="off"),
        "a":dict(speed="0",moving="2025-01-01T00:00:00+00:00"),"f":{"main":"off"},"p":{"main":"待机中"}},{},False),
      ("unknown","unknown",{},{},True),("unavailable","unavailable",{},{},True),
      ("invalid",None,{"w":dict(hh="1.5",mm="60",temp="nan",water="-1",energy="inf",totalwater="unknown",totalenergy="-1",cycles="1000000001"),
        "b":dict(temp="100",target="46",steriletime="-1",lightremain="-1",heatremain="unknown"),
        "a":dict(speed="-1",upper="50",lower="50",fault="unknown"),
        "p":dict(ppc="101",ro="-1",fault="unknown",bits="2",tds="NaN",temp="101",volume="-1",duration="unknown")},
        {"m":{"main":dict(temperature=True,current_temperature=81,fan_mode="invalid")},
         "s":{"main":dict(temperature=31,current_temperature=-51)},
         "a":{"moving":{"event_type":"位置上报","当前位置（事件上报用）":True}},
         "f":{"main":dict(percentage=101,preset_mode="invalid")}},False),
      ("boundary",None,{"w":dict(hh="255",mm="59",temp="0",water="0",energy="0",cycles="0"),
        "b":dict(temp="-30",target="45",steriletime="0",lightremain="0",heatremain="0"),
        "a":dict(speed="0",upper="0",lower="100",moving="2025-01-01T00:00:00+00:00"),
        "p":dict(ppc="0",ro="100",fault="0",bits="0",temp="100",tds="0",volume="0",duration="0")},
        {"m":{"main":dict(temperature=16,current_temperature=-50)},
         "s":{"main":dict(temperature=30,current_temperature=80)},
         "a":{"final":{"event_type":"最终位置上报","当前位置（事件上报用）":0}},
         "f":{"main":dict(percentage=0,preset_mode="直吹风")}},False),
      ("alternate",None,{"w":dict(phase="预约运行中",mode="暂停",cycle="off"),
        "m":{"main":"dry"},"s":{"main":"fan_only"},
        "b":dict(temp="unknown",heat="off",vent="on",sterilize="杀菌完成"),
        "a":dict(speed="2",fault="故障"),"p":dict(fault="1",bits="unknown",mode="水质优先")},
        {"f":{"main":dict(percentage=100,preset_mode="循环风")}},False),
      ("mixed",None,{"w":dict(phase="故障",message="错误"),"m":{"main":"unknown"},"s":{"main":"cool"},
        "b":dict(heat="unknown",vent="unavailable",blow="off",light="unknown",temp="unknown",
                 sterilize="unknown",lighttimer="unknown",heattimer="unknown",fault="unknown"),
        "a":dict(speed="0",moving="2026-01-01T00:00:00+00:00",fault="无故障"),
        "p":dict(ppc="unknown",ro="15",fault="0",bits="unknown")},
        {"f":{"main":dict(percentage=40,preset_mode="自然风")},
         "b":{"main":dict(current_temperature=None,preset_mode="unknown")}},False)):
        s={k:{role:uniform if uniform is not None else v for role,v in values.items()} for k,values in STATES.items()}
        a={} if empty else copy.deepcopy(ATTRS)
        for k,values in changes.items():s[k].update(values)
        for k,values in attrs.items():
            for role,v in values.items():a.setdefault(k,{}).setdefault(role,{}).update(v)
        yield name,s,a

def is_number(v):
    try:return math.isfinite(float(v))
    except (ValueError,TypeError,OverflowError):return False

def as_timestamp(v,default=None):
    try:return datetime.fromisoformat(v).timestamp()
    except (ValueError,TypeError,OverflowError):return default

class ApplianceParityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bridge_tests.ApplianceBridgeTests.setUp(self)
        self.bridge=self.agent.native_appliances
        source="{%- set devices = "+json.dumps(self.appliance_data,ensure_ascii=False)+" -%}"+BODY
        extractor=import_module("nexora_adapter_test.binding_extractor")
        self.assertEqual(extractor.extract(source,"LuxeApplianceQuery"),self.appliance_data,
                         "Original template fingerprint mismatch")
        self.template=Environment().from_string(source)

    def load_profile(self,s,a):
        for d,row in self.appliance_data.items():
            for role,eid in row["ids"].items():
                snap=state(eid,**a.get(d,{}).get(role,{}))
                snap.state=s[d][role]
                self.agent.hass.states[eid]=snap

    def original(self,slots):
        states=self.agent.hass.states
        return self.template.render(**slots,
            states=lambda eid:states[eid].state if eid in states else "unknown",
            state_attr=lambda eid,key:states[eid].attributes.get(key) if eid in states else None,
            is_number=is_number,as_timestamp=as_timestamp)

    async def test_all_78_capabilities_across_eight_profiles(self):
        caps=[c for c in self.menu.capabilities.values() if self.bridge.owns(c["id"])]
        self.assertEqual(len(caps),78)
        count=0
        for case,s,a in profiles():
            self.load_profile(s,a)
            for cap in caps:
                with self.subTest(case=case,cap=cap["id"]):
                    query=self.menu._query(cap["id"],{})
                    old=self.original(query.slots)
                    new=await self.bridge.async_execute(self.agent.hass,self.agent.resolver,
                        cap,query,"zh-CN",Response,current=lambda:True)
                    self.assertIsNone(new.error)
                    self.assertEqual(new.response.speech,old)
                    count+=1
        self.assertEqual(count,624)
        self.it.async_handle.assert_not_awaited()
        print("V100_NATIVE_APPLIANCE_PARITY=624; capabilities=78; profiles=8")

    async def ask(self,q,cid="appliance-parity"):
        return await bridge_tests.ApplianceBridgeTests.ask(self,q,cid)

    async def test_all_24_scenes_across_four_profiles_menu_and_language(self):
        scenes=[sid for sid in self.menu.scenes if sid.startswith("scene.appliance.")]
        self.assertEqual(len(scenes),24)
        async def old_handle(hass,domain,intent,slots,sentence,*args,**kw):
            self.assertEqual(intent,"LuxeApplianceQuery")
            cap,expected=self.by_sentence[sentence]
            values={k:v["value"] for k,v in slots.items()}
            self.assertEqual(values,expected)
            self.calls.append(cap["id"])
            response=Response("zh-CN")
            response.async_set_speech(self.original(values))
            return response
        self.it.async_handle=AsyncMock(side_effect=old_handle)
        count=0
        for case,s,a in profiles():
            if case not in {"active","off","unknown","mixed"}:
                continue
            self.load_profile(s,a)
            visible=lambda c:self.agent.resolver.status(c,self.agent.hass.states.get)!="hidden"
            for sid in scenes:
                with self.subTest(case=case,scene=sid):
                    self.agent.native_appliances=None
                    self.calls.clear()
                    await self.ask("help","old")
                    path=regression.path_for(self.menu,sid,"scene",visible)
                    old=await self.ask(path,"old")
                    self.assertTrue(self.calls)
                    self.assertTrue(set(self.calls)<=set(self.menu.scenes[sid].members))
                    self.agent.native_appliances=self.bridge
                    self.it.async_handle.reset_mock()
                    await self.ask("help","new")
                    new=await self.ask(path,"new")
                    self.assertEqual(new,old)
                    self.it.async_handle.assert_not_awaited()
                    phrases=[q for q,target in self.menu.scene_language.exact.items() if target==sid]
                    self.assertTrue(phrases)
                    await self.ask("exit","new")
                    natural=await self.ask(phrases[0],"new")
                    self.assertEqual(natural,old)
                    self.it.async_handle.assert_not_awaited()
                    count+=1
        self.assertEqual(count,96)
        self.conv.async_converse.assert_not_awaited()
        print("V100_NATIVE_APPLIANCE_SCENES=96; scenes=24; profiles=4; menu_and_language=true")
