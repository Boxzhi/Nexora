import unittest
from types import SimpleNamespace as NS
from importlib import import_module
from test_v053_menu_regression import CompleteSceneAgentTests,path_for
from test_v100_ha_reader import Registry,entry,state
from unittest.mock import patch
from collections import Counter

AREAS=("ke_ting","ke_ting","ke_ting","can_ting","can_ting","zhu_wo","ci_wo",
       "er_tong_fang","xuan_guan","xuan_guan","guo_dao","chu_fang","wei_sheng_jian",
       "wei_sheng_jian","yang_tai")

class NativeBridgeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        CompleteSceneAgentTests.setUp(self)
        self.reader=import_module("nexora_adapter_test.data_access.ha_reader").HAEntityReader
        bridge=import_module("nexora_adapter_test.providers.lights.bridge")
        self.targets=dict(self.agent.resolver.targets)
        fixtures=[c for c in self.menu.capabilities.values() if c.get("native_slots") and c["slots"]["light_query"]=="single_state"]
        self.data={}
        states={}
        entries=[]
        for i,(cap,area) in enumerate(zip(fixtures,AREAS)):
            eid=self.targets[cap["category"]]
            name=self.menu.items[cap["category"]].name
            name={"人体存在平板灯":"卫生间平板灯","智能浴霸S1灯":"浴霸灯"}.get(name,name)
            self.data[eid]=[name,area]
            s=state(eid,supported_color_modes=["color_temp"],color_mode="color_temp",
                    brightness=128,color_temp_kelvin=3000)
            s.state="off"
            states[eid]=s
            entries.append(entry(eid,"stable-"+str(i)))
        self.registry=Registry(*entries)
        self.agent.hass=NS(states=states)
        self.agent.native_lights=bridge.NativeLightsBridge(lambda hass:self.reader(hass.states,self.registry))
        # Simulate the already-verified template extraction boundary.
        self.agent.resolver.extractor.data["LuxeLightQuery"]=self.data
    async def ask(self,q,cid="native"):
        return await CompleteSceneAgentTests.ask(self,q,cid)
    async def test_scene_native_no_intent_dispatch_and_rollback(self):
        answer=await self.ask("全屋照明概况")
        self.assertIn("灯具总数：15组",answer)
        self.assertIn("已关闭：15组",answer)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()
        self.assertIn("native_lights:completed",self.agent.diagnostics_snapshot())
        self.agent.native_lights=None
        await self.ask("exit")
        await self.ask("全屋照明概况")
        self.assertTrue(self.calls)
    async def test_single_fixture_and_other_modules(self):
        self.assertIn("已关闭",await self.ask("客厅吸顶灯状态如何"))
        self.it.async_handle.assert_not_awaited()
        await self.ask("exit")
        self.assertIn("83.36元",await self.ask("燃气余额是多少"))
        self.assertEqual(self.calls,["utility.gas.basic.balance"])
    async def test_missing_verified_mapping_does_not_execute_legacy(self):
        self.agent.resolver.extractor.data.clear()
        self.assertIn("映射不可用",await self.ask("全屋有哪些灯开着"))
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()
    async def test_direct_bridge_rejects_modified_slots(self):
        cap=self.menu.capabilities["lights.all.total"]
        q=self.menu._query(cap["id"],{})
        bad={**cap,"slots":{"light_query":"all_on","luxe_light_scope":"all"}}
        result=await self.agent.native_lights.async_execute(self.agent.hass,self.agent.resolver,bad,q,
            "zh-CN",self.it.IntentResponse,current=lambda:True)
        self.assertIsNotNone(result.error)
        self.it.async_handle.assert_not_awaited()
