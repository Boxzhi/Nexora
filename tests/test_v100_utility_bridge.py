import unittest
from types import SimpleNamespace as NS
from importlib import import_module
import test_v100_lights_bridge as lights
from test_v100_utility_parity import SOURCE,NOW,TZ,profile,Reader,as_datetime,as_timestamp,is_number
from datetime import timedelta
from jinja2 import Environment
from unittest.mock import AsyncMock
from test_v053_menu_regression import path_for,INPUTS
from test_v100_ha_reader import Registry,entry,state,TemplateListWrapper

class UtilityBridgeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        lights.NativeBridgeTests.setUp(self)
        self.light_backend=self.agent.native_lights
        bindings=import_module("nexora_adapter_test.providers.utilities.utility_templates")
        profile_obj=bindings.extract(SOURCE)
        fake=Reader()
        self.now=NOW.replace(day=27)
        self.fake=fake
        profile(fake,profile_obj,self.now,"normal")
        # Reproduce all six HA historical cache wrapper attributes.
        for role in ('h.j','h.l','h.g'):
            eid=profile_obj.refs[role].entity_id
            attrs=fake.values[eid][1]
            for key in ('daily','monthly','usage','charge'):
                if key in attrs:
                    attrs[key]=TemplateListWrapper(attrs[key])
        entries=list(self.registry.entries)
        for eid,(v,attrs) in fake.values.items():
            st=state(eid,**attrs)
            st.state=v
            self.agent.hass.states[eid]=st
            entries.append(entry(eid,"reg:"+eid))
        self.registry=Registry(*entries)
        mod=import_module("nexora_adapter_test.providers.utilities.bridge")
        self.agent.native_utilities=mod.NativeUtilityBridge(lambda hass:self.reader(hass.states,self.registry),lambda hass:self.now)
        self.agent.resolver.extractor.data["LuxeUtilityQuery"]=profile_obj

    async def ask(self,q,cid="utility-native"):
        return await lights.NativeBridgeTests.ask(self,q,cid)

    async def test_native_balance_summary_and_history_no_intent_execution(self):
        self.assertIn("70.60元",await self.ask("燃气余额是多少"))
        await self.ask("exit")
        text=await self.ask("所有账户概况")
        self.assertIn("24.99元",text)
        self.assertIn("93.92元",text)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()
        self.assertIn("native_utilities:completed",self.agent.diagnostics_snapshot())
        cap=self.menu.capabilities["utility.electric.j.history.h_month_usage.h_month_usage_explicit"]
        reply=self.menu._query(cap["id"],{"year":2026,"month":11})
        result=await self.agent.native_utilities.async_execute(self.agent.hass,self.agent.resolver,cap,reply,
            "zh-CN",self.it.IntentResponse,current=lambda:True)
        self.assertIsNone(result.error)
        self.assertIn("11.11度",result.response.as_dict()["speech"]["plain"]["speech"])

    async def test_independent_rollback(self):
        self.assertIn("70.60元",await self.ask("燃气余额是多少"))
        await self.ask("exit")
        self.agent.native_utilities=None
        self.assertIn("83.36元",await self.ask("燃气余额是多少"))
        self.assertEqual(self.calls,["utility.gas.basic.balance"])
        self.assertIs(self.agent.native_lights,self.light_backend)

    async def test_missing_mapping_and_tampered_contract_fail_closed(self):
        backend=self.agent.native_utilities
        cap=self.menu.capabilities["utility.gas.basic.balance"]
        reply=self.menu._query(cap["id"],{})
        args=(self.agent.hass,self.agent.resolver)
        bad={**cap,"slots":{**cap["slots"],"utility_metric":"debt"}}
        r=await backend.async_execute(*args,bad,reply,"zh-CN",self.it.IntentResponse,current=lambda:True)
        self.assertIsNotNone(r.error)
        del self.agent.resolver.extractor.data["LuxeUtilityQuery"]
        r=await backend.async_execute(*args,cap,reply,"zh-CN",self.it.IntentResponse,current=lambda:True)
        self.assertIn("映射不可用",r.error)
        self.it.async_handle.assert_not_awaited()

    async def test_superseded_no_fallback(self):
        cap=self.menu.capabilities["utility.gas.basic.balance"]
        r=await self.agent.native_utilities.async_execute(self.agent.hass,self.agent.resolver,cap,self.menu._query(cap["id"],{}),
            "zh-CN",self.it.IntentResponse,current=lambda:False)
        self.assertIn("会话已更新",r.error)
        self.it.async_handle.assert_not_awaited()

    def test_extractor_refresh_and_changed_schema(self):
        extractor=import_module("nexora_adapter_test.binding_extractor").BindingExtractor()
        handler=NS(intent_type="LuxeUtilityQuery",config={"speech":{"text":NS(template=SOURCE)}})
        self.assertEqual(extractor.refresh([handler]),{"LuxeUtilityQuery"})
        self.assertIn("LuxeUtilityQuery",extractor.data)
        handler.config["speech"]["text"].template=SOURCE.replace("7200","3600")
        extractor.refresh([handler])
        self.assertNotIn("LuxeUtilityQuery",extractor.data)

    async def test_all_65_scenes_native_vs_legacy_composed_replies(self):
        backend=self.agent.native_utilities
        template=Environment().from_string(SOURCE)
        globals=dict(states=self.fake.state,state_attr=self.fake.attr,is_state=lambda e,v:self.fake.state(e)==v,
            now=lambda:self.now,timedelta=timedelta,as_datetime=as_datetime,as_timestamp=as_timestamp,
            as_local=lambda d:d.astimezone(TZ),is_number=is_number)
        async def legacy(hass,domain,intent,slots,sentence,*args,**kwargs):
            self.assertEqual(intent,"LuxeUtilityQuery")
            response=self.it.IntentResponse("zh-CN")
            response.async_set_speech(template.render(**globals,**{k:v["value"] for k,v in slots.items()}).strip())
            return response
        self.it.async_handle=AsyncMock(side_effect=legacy)
        scenes=[(cid,spec) for cid,spec in self.menu.scenes.items() if cid.startswith("scene.utility.")]
        self.assertEqual(len(scenes),65)
        async def query(cid):
            await self.ask("help")
            text=await self.ask(path_for(self.menu,cid,"scene"))
            cap=self.menu._parameter_cap(cid)
            if cap.get("parameter"):
                self.assertIn("请输入",text)
                text=await self.ask(INPUTS[cap["parameter"]])
            return text
        compared=0
        for cid,spec in scenes:
            with self.subTest(scene=cid):
                self.agent.native_utilities=backend
                calls=self.it.async_handle.await_count
                before=self.agent.diagnostics_snapshot().get("native_utilities:completed",{}).get("count",0)
                actual=await query(cid)
                self.assertEqual(self.it.async_handle.await_count,calls)
                after=self.agent.diagnostics_snapshot().get("native_utilities:completed",{}).get("count",0)
                self.assertEqual(after-before,len(spec.members))
                self.agent.native_utilities=None
                expected=await query(cid)
                self.assertEqual(self.it.async_handle.await_count-calls,len(spec.members))
                self.assertEqual(actual,expected)
                compared+=1
        self.assertEqual(compared,65)
        self.assertNotIn("native_utilities:error",self.agent.diagnostics_snapshot())
        self.conv.async_converse.assert_not_awaited()
        print("V100_NATIVE_UTILITY_SCENES=65")

    async def test_invalid_snapshot_diagnostic_is_redacted_and_no_fallback(self):
        backend=self.agent.native_utilities
        profile=self.agent.resolver.extractor.data["LuxeUtilityQuery"]
        eid=profile.refs["h.j"].entity_id
        self.agent.hass.states[eid].attributes["daily"]=object()
        cap=self.menu.capabilities["utility.electric.j.history.h_month_usage.h_month_usage_explicit"]
        reply=self.menu._query(cap["id"],{"year":2026,"month":11})
        with self.assertLogs("nexora_adapter_test.providers.utilities.bridge",level="WARNING") as logs:
            r=await backend.async_execute(self.agent.hass,self.agent.resolver,cap,reply,"zh-CN",self.it.IntentResponse,current=lambda:True)
        self.assertIn("查询暂时失败",r.error)
        self.assertIn("phase=read_evaluate type=ValueError"," ".join(logs.output))
        self.assertNotIn(eid," ".join(logs.output))
        self.it.async_handle.assert_not_awaited()
