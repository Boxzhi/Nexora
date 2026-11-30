import unittest
from types import SimpleNamespace as NS
from importlib import import_module
import test_v100_lights_bridge as lights
import test_v100_appliance_provider as provider_tests
from test_v100_ha_reader import Registry,entry,state

class ApplianceBridgeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        lights.NativeBridgeTests.setUp(self)
        self.light_backend=self.agent.native_lights
        self.appliance_data=provider_tests.data()
        # Device labels follow the original scene vocabulary; all entity IDs are synthetic.
        names={"w":"海尔洗衣机","m":"主卧空调","s":"次卧空调","b":"米家浴霸",
               "a":"智能晾衣架","f":"餐厅风扇","p":"米家净水器"}
        for d,row in self.appliance_data.items():
            row["name"]=names[d]
        defaults={"w":{"power":"off","totalwater":"1234","totalenergy":"10.25","cycles":"123"},
                  "m":{"main":"off"},"s":{"main":"off"}}
        entries=list(self.registry.entries)
        for d,row in self.appliance_data.items():
            for role,eid in row["ids"].items():
                s=state(eid)
                s.state=defaults.get(d,{}).get(role,"unknown")
                self.agent.hass.states[eid]=s
                entries.append(entry(eid,"reg:"+eid))
        self.registry=Registry(*entries)
        bridge=import_module("nexora_adapter_test.providers.appliances.bridge")
        self.agent.native_appliances=bridge.NativeApplianceBridge(lambda hass:self.reader(hass.states,self.registry))
        self.agent.resolver.extractor.data["LuxeApplianceQuery"]=self.appliance_data

    async def ask(self,q,cid="appliance-native"):
        return await lights.NativeBridgeTests.ask(self,q,cid)

    async def test_native_single_and_group_with_no_intent_execution(self):
        self.assertIn("已关机",await self.ask("洗衣机现在状态如何"))
        self.assertIn("10.25",await self.ask("洗衣机累计用电量"))
        await self.ask("exit")
        self.assertIn("0台",await self.ask("家里开了几台空调"))
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()
        self.assertIn("native_appliances:completed",self.agent.diagnostics_snapshot())

    async def test_independent_backend_options_and_legacy_utility(self):
        await self.ask("全屋灯光概况")
        self.assertIn("native_lights:completed",self.agent.diagnostics_snapshot())
        await self.ask("exit")
        await self.ask("燃气余额是多少")
        self.assertEqual(self.calls,["utility.gas.basic.balance"])
        self.agent.native_appliances=None
        await self.ask("exit")
        await self.ask("洗衣机现在状态如何")
        self.assertIn("appliance.washer.status",self.calls)
        self.assertIs(self.agent.native_lights,self.light_backend)

    async def test_missing_mapping_and_tampered_slots_fail_closed(self):
        cap=self.menu.capabilities["appliance.washer.power"]
        reply=self.menu._query(cap["id"],{})
        backend=self.agent.native_appliances
        args=(self.agent.hass,self.agent.resolver)
        bad={**cap,"slots":{"luxe_appliance_device":"f","luxe_appliance_query":"status"}}
        result=await backend.async_execute(*args,bad,reply,"zh-CN",self.it.IntentResponse,current=lambda:True)
        self.assertIsNotNone(result.error)
        del self.agent.resolver.extractor.data["LuxeApplianceQuery"]
        result=await backend.async_execute(*args,cap,reply,"zh-CN",self.it.IntentResponse,current=lambda:True)
        self.assertIn("映射不可用",result.error)
        self.it.async_handle.assert_not_awaited()

    async def test_superseded_query_no_fallback(self):
        cap=self.menu.capabilities["appliance.washer.power"]
        result=await self.agent.native_appliances.async_execute(self.agent.hass,self.agent.resolver,
            cap,self.menu._query(cap["id"],{}),"zh-CN",self.it.IntentResponse,current=lambda:False)
        self.assertIn("会话已更新",result.error)
        self.it.async_handle.assert_not_awaited()
