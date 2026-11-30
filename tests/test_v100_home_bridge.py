import unittest
import json
from pathlib import Path
from test_v053_menu_regression import path_for
from types import SimpleNamespace as NS
from importlib import import_module
from unittest.mock import AsyncMock
from copy import deepcopy
import test_v100_lights_bridge as lights
from test_v100_home_foundation import fixture
from home_profiles import profile
from test_v100_ha_reader import Registry,entry,state

class HomeBridgeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        lights.NativeBridgeTests.setUp(self)
        self.light_backend=self.agent.native_lights
        self.home_data=fixture()
        self.home_data["family"]["爷爷"]=["device_tracker.test_grandfather"]
        self.values=profile(self.home_data,"all_on")
        entries=list(self.registry.entries)
        for eid,(v,attrs) in self.values.items():
            st=state(eid,**attrs)
            st.state=v
            self.agent.hass.states[eid]=st
            entries.append(entry(eid,"reg:"+eid))
        self.registry=Registry(*entries)
        mod=import_module("nexora_adapter_test.providers.home.bridge")
        self.agent.native_home=mod.NativeHomeBridge(lambda hass:self.reader(hass.states,self.registry))
        self.agent.resolver.extractor.data["LuxeHomeQuery"]=self.home_data

    async def ask(self,q,cid="home-native"):
        return await lights.NativeBridgeTests.ask(self,q,cid)

    async def test_home_queries_and_independent_backend(self):
        r=await self.ask("全屋概况")
        self.assertIn("洗衣机（洗涤）",r)
        self.assertIn("15组开启",r)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()
        self.assertIn("native_home:completed",self.agent.diagnostics_snapshot())
        self.agent.native_lights=None
        self.agent.native_appliances=None
        self.agent.native_utilities=None
        await self.ask("exit")
        self.assertEqual(await self.ask("全屋概况"),r)
        self.it.async_handle.assert_not_awaited()

    async def test_home_rollback_without_changing_lights(self):
        self.assertIn("已上锁",await self.ask("门锁有没有上锁"))
        await self.ask("exit")
        self.agent.native_home=None
        await self.ask("门锁有没有上锁")
        self.assertEqual(self.calls,["home.access.door.lock_all"])
        self.assertIs(self.agent.native_lights,self.light_backend)

    async def test_tampered_contract_missing_mapping_and_stale_session(self):
        cap=self.menu.capabilities["home.access.door.lock_all"]
        reply=self.menu._query(cap["id"],{})
        backend=self.agent.native_home
        args=(self.agent.hass,self.agent.resolver)
        result=await backend.async_execute(*args,cap,reply,"zh-CN",self.it.IntentResponse,current=lambda:False)
        self.assertIn("会话已更新",result.error)
        bad={**cap,"slots":{**cap["slots"],"luxe_home_query":"door"}}
        result=await backend.async_execute(*args,bad,reply,"zh-CN",self.it.IntentResponse,current=lambda:True)
        self.assertIsNotNone(result.error)
        del self.agent.resolver.extractor.data["LuxeHomeQuery"]
        result=await backend.async_execute(*args,cap,reply,"zh-CN",self.it.IntentResponse,current=lambda:True)
        self.assertIn("映射不可用",result.error)
        self.it.async_handle.assert_not_awaited()

    async def test_mapping_change_during_snapshot_fails_closed(self):
        cap=self.menu.capabilities["home.access.door.lock_all"]
        reply=self.menu._query(cap["id"],{})
        backend=self.agent.native_home
        reader=self.reader(self.agent.hass.states,self.registry)
        original=reader.async_read_selected
        async def changed(refs,attrs):
            result=await original(refs,attrs)
            self.agent.resolver.extractor.data["LuxeHomeQuery"]=deepcopy(self.home_data)
            return result
        reader.async_read_selected=changed
        backend.reader_factory=lambda hass:reader
        result=await backend.async_execute(self.agent.hass,self.agent.resolver,cap,reply,"zh-CN",self.it.IntentResponse,current=lambda:True)
        self.assertIn("映射已更新",result.error)
        self.it.async_handle.assert_not_awaited()

    def test_mapping_ttl_flag_not_mapping_loss(self):
        self.agent.resolver.invalidate()
        self.assertTrue(self.agent.resolver.needs_refresh("zh-CN"))
        self.assertIs(self.agent.resolver.extractor.data["LuxeHomeQuery"],self.home_data)

    async def test_all_visible_home_scenes_vs_original_composed_replies(self):
        expected=json.loads((Path(__file__).parent/"fixtures/v100_home_legacy_scene.json").read_text())
        backend=self.agent.native_home
        async def legacy(hass,domain,intent,slots,sentence,*args,**kwargs):
            self.assertEqual(intent,"LuxeHomeQuery")
            values={k:v["value"] for k,v in slots.items()}
            key=values["luxe_home_query"]+"|"+values["luxe_home_target"]
            response=self.it.IntentResponse("zh-CN")
            response.async_set_speech(expected[key])
            return response
        self.it.async_handle=AsyncMock(side_effect=legacy)
        visible=lambda cap:self.agent.resolver.status(cap,self.agent.hass.states.get)!="hidden"
        scenes=[(cid,spec) for cid,spec in self.menu.scenes.items() if cid.startswith("scene.home.")]
        self.assertEqual(len(scenes),24)
        hidden=[cid for cid,_ in scenes if not self.menu._available(cid,visible)]
        self.assertEqual(hidden,["scene.home.access.windows"])
        compared=0
        for cid,spec in scenes:
            if cid in hidden:
                continue
            with self.subTest(scene=cid):
                async def query():
                    await self.ask("help")
                    return await self.ask(path_for(self.menu,cid,"scene",visible))
                self.agent.native_home=backend
                calls=self.it.async_handle.await_count
                before=self.agent.diagnostics_snapshot().get("native_home:completed",{}).get("count",0)
                actual=await query()
                self.assertEqual(self.it.async_handle.await_count,calls)
                after=self.agent.diagnostics_snapshot().get("native_home:completed",{}).get("count",0)
                self.assertEqual(after-before,len(spec.members))
                self.agent.native_home=None
                legacy_reply=await query()
                self.assertEqual(self.it.async_handle.await_count-calls,len(spec.members))
                self.assertEqual(actual,legacy_reply)
                compared+=1
        self.assertEqual(compared,23)
        self.assertNotIn("native_home:error",self.agent.diagnostics_snapshot())
        self.conv.async_converse.assert_not_awaited()
        print("V100_NATIVE_HOME_SCENES=23; HIDDEN_WINDOWS=1")
