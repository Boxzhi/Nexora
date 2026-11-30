"""Independent original-template versus native speech, with synthetic entities.

The original logic body is fingerprint-checked against binding_extractor.SCHEMAS.
The private first assignment was removed and replaced with synthetic bindings.
This test executes the legacy Jinja only in tests, never in native production.
"""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from jinja2 import Environment
import test_v100_lights_bridge as bridge_tests
import test_v053_menu_regression as regression
from unittest.mock import AsyncMock
from test_v100_ha_reader import state
from test_agent import Response
from importlib import import_module

BODY=(Path(__file__).parent/"fixtures"/"v100_legacy_lights_body.jinja").read_text()

def template_source(data):
    return "{%- set lights = "+json.dumps(data,ensure_ascii=False)+" -%}\n"+BODY

def make_cases():
    # 15 lights each; all metrics evaluated in each scenario.
    base={"supported_color_modes":["color_temp"],"color_mode":"color_temp",
          "brightness":128,"color_temp_kelvin":3500,"color_temp":250}
    def rows(status,attrs=None):
        return [(status,dict(base if attrs is None else attrs)) for _ in range(15)]
    yield "all_off",rows("off")
    yield "all_on",rows("on")
    yield "mixed",[(("on","off","unavailable","unknown","missing")[i%5],dict(base)) for i in range(15)]
    yield "capabilities",[
        ("on",{**base,"supported_color_modes":(["onoff"],["brightness"],["color_temp"],[],["hs"])[i%5]})
        for i in range(15)]
    yield "mired",[
        ("on",{**base,"color_temp_kelvin":v,"color_temp":m}) for v,m in
        zip([None,False,0,-1,100001,float("nan"),float("inf"),"3000",100000,3000.5,1,True,2500,2501.5,0.01],
            [250,10,1000000,9,1000001,250,250,True,250,250,250,False,250,250,250])]
    yield "brightness_boundaries",[
        ("on",{**base,"brightness":v}) for v in
        [0,1,127,128,255,256,-1,True,False,None,"128",float("nan"),float("inf"),0.5,2.55]]
    yield "different_color_mode",rows("on",{**base,"color_mode":"hs"})
    yield "unknown_support",rows("on",{"brightness":255,"color_temp_kelvin":3000})

class ParityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        bridge_tests.NativeBridgeTests.setUp(self)
        self.bridge=self.agent.native_lights
        source=template_source(self.data)
        extractor=import_module("nexora_adapter_test.binding_extractor")
        self.assertEqual(extractor.extract(source,"LuxeLightQuery"),self.data,
                         "Original logic body fingerprint mismatch")
        self.template=Environment().from_string(source)
    async def test_144_capabilities_across_eight_state_profiles(self):
        caps=[c for c in self.menu.capabilities.values() if self.bridge.owns(c["id"])]
        self.assertEqual(len(caps),144)
        compared=0
        for case,rows in make_cases():
            states={}
            for (eid,_),(status,attrs) in zip(self.data.items(),rows):
                if status!="missing":
                    s=state(eid,**attrs)
                    s.state=status
                    states[eid]=s
            self.agent.hass=NS(states=states)
            for cap in caps:
                with self.subTest(case=case,cap=cap["id"]):
                    reply=self.menu._query(cap["id"],{})
                    slots=dict(reply.slots)
                    if cap.get("native_slots"):
                        slots["luxe_light_id"]=self.targets[cap["category"]]
                    old=self.template.render(**slots,
                        states=lambda eid:states[eid].state if eid in states else "unknown",
                        state_attr=lambda eid,key:states[eid].attributes.get(key) if eid in states else None)
                    new=await self.bridge.async_execute(self.agent.hass,self.agent.resolver,cap,reply,
                        "zh-CN",Response,current=lambda:True)
                    self.assertIsNone(new.error)
                    self.assertEqual(new.response.speech,old)
                    compared+=1
        self.assertEqual(compared,1152)
        self.it.async_handle.assert_not_awaited()
        print("V100_NATIVE_LIGHT_PARITY=1152; capabilities=144; profiles=8")

    async def ask(self,q,cid="scene-parity"):
        return await bridge_tests.NativeBridgeTests.ask(self,q,cid)

    async def test_all_37_light_scenes_menu_and_language_parity(self):
        scenes=[sid for sid in self.menu.scenes if sid.startswith("scene.lights.")]
        self.assertEqual(len(scenes),37)
        self.assertEqual(len(self.data),15)
        async def old_handle(hass,domain,intent,slots,sentence,*args,**kw):
            self.assertEqual(intent,"LuxeLightQuery")
            cap,expected=self.by_sentence[sentence]
            values={k:v["value"] for k,v in slots.items()}
            self.assertEqual(values,expected)
            self.calls.append(cap["id"])
            response=Response("zh-CN")
            response.async_set_speech(self.template.render(**values,
                states=lambda eid:hass.states[eid].state if eid in hass.states else "unknown",
                state_attr=lambda eid,key:hass.states[eid].attributes.get(key) if eid in hass.states else None))
            return response
        self.it.async_handle=AsyncMock(side_effect=old_handle)
        count=0
        for case,rows in make_cases():
            if case not in {"all_off","all_on","mixed","capabilities"}:
                continue
            states={}
            for (eid,_),(status,attrs) in zip(self.data.items(),rows):
                if status!="missing":
                    s=state(eid,**attrs)
                    s.state=status
                    states[eid]=s
            self.agent.hass=NS(states=states)
            self.agent.resolver.modes.clear()
            visible=lambda c:self.agent.resolver.status(c,states.get)!="hidden"
            for sid in scenes:
                with self.subTest(case=case,scene=sid):
                    self.agent.native_lights=None
                    self.calls.clear()
                    await self.ask("help","old")
                    path=regression.path_for(self.menu,sid,"scene",visible)
                    old=await self.ask(path,"old")
                    self.assertTrue(self.calls)
                    self.assertTrue(set(self.calls)<=set(self.menu.scenes[sid].members))
                    self.agent.native_lights=self.bridge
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
        self.assertEqual(count,148)
        self.conv.async_converse.assert_not_awaited()
        print("V100_NATIVE_LIGHT_SCENES=148; scenes=37; profiles=4; menu_and_language=true")
