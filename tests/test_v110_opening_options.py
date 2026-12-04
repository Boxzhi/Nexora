import unittest
from types import SimpleNamespace as NS
from dataclasses import replace
from test_v100_utility_options import load_flow
from test_v100_binding_storage import Backend
from test_v100_provider_roles import inventory
from test_v100_discovery_scanner import ent
from nexora_menu_test.discovery.provider_editor import ProviderEditor
from nexora_menu_test.discovery.storage import BindingStorage,encode
from nexora_menu_test.discovery.provider_roles import discover_provider_roles,proposal
from nexora_menu_test.core.bindings import BindingSnapshot,BindingOrigin,BindingDisposition,EntityRef

class OpeningOptions(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.backend=Backend()
        self.inventory=inventory(ent("cover.a",name="东窗帘",device_class="curtain"),
                                 ent("cover.b",name="无类别窗帘"),
                                 ent("cover.garage",device_class="garage"),
                                 ent("binary_sensor.a",name="门磁",device_class="window"),
                                 ent("sensor.vendor",name="厂商开合状态"))
        async def sources(i):
            return discover_provider_roles(i)
        self.editor=ProviderEditor(BindingStorage(self.backend),lambda:self.inventory,sources)
        self.flow=load_flow()()
        self.flow.config_entry=NS(data={},options={"other":"retain"})
        self.flow._binding_editor=lambda:self.editor

    async def choose(self,kind,action,entity):
        await self.flow.async_step_bindings()
        await self.flow.async_step_binding_home()
        f=await self.flow.async_step_binding_action({"group":"opening_manager_"+kind,"action":action})
        choices=f["data_schema"][("opening",None)]
        key=next(k for k,v in choices.items() if entity in v)
        return await self.flow.async_step_opening_select({"opening":key})

    async def test_contact_explicit_purpose_and_confirmation(self):
        f=await self.choose("contact","candidate","binary_sensor.a")
        self.assertIn(("purpose",None),f["data_schema"])
        data=dict(entity="binary_sensor.a",name="鞋柜门",purpose="custom",custom_purpose="鞋柜",
                  open_value="off",closed_value="on",include_overview=True,include_safety=False,confirm=False)
        self.assertEqual((await self.flow.async_step_opening_edit(data))["errors"]["base"],"binding_confirm_required")
        self.assertEqual(self.backend.writes,0)
        data["confirm"]=True
        self.assertEqual((await self.flow.async_step_opening_edit(data))["data"],{"other":"retain"})
        b=self.editor.storage.snapshot.bindings[0]
        self.assertEqual(dict(b.options)["purpose"],"custom")
        self.assertEqual(dict(b.options)["open_value"],"off")
        self.assertEqual(b.name,"鞋柜门")
        self.assertEqual(self.backend.writes,1)

    async def test_manual_curtain_and_exclusion_restore(self):
        f=await self.choose("curtain","edit","cover.b")
        choices=next(v for (k,d),v in f["data_schema"].items() if k=="entity")
        self.assertNotIn("cover.garage",choices)
        self.assertNotIn(("purpose",None),f["data_schema"])
        data=dict(entity="cover.b",name="西窗帘",include_overview=True,confirm=True)
        await self.flow.async_step_opening_edit(data)
        self.assertEqual(self.editor.storage.snapshot.bindings[0].name,"西窗帘")
        await self.choose("curtain","exclude","cover.b")
        self.assertEqual((await self.flow.async_step_opening_decision({"confirm":False}))["errors"]["base"],"binding_confirm_required")
        await self.flow.async_step_opening_decision({"confirm":True})
        self.assertEqual(self.editor.storage.snapshot.bindings[0].disposition,BindingDisposition.EXCLUDED)
        await self.choose("curtain","restore","cover.b")
        await self.flow.async_step_opening_decision({"confirm":True})
        self.assertEqual(self.editor.storage.snapshot.bindings,())
        self.assertEqual(self.backend.writes,3)

    async def test_legacy_duplicate_not_offered_and_stale_inventory_rejected(self):
        ref=self.inventory.entities[0].ref
        ref=next(e.ref for e in self.inventory.entities if e.ref.entity_id=="cover.a")
        old=replace(proposal("home.curtain.主卧",{"cover":(ref,)},BindingOrigin.MANUAL),
                    disposition=BindingDisposition.ACTIVE)
        self.backend.data=encode(BindingSnapshot(1,(old,)))
        await self.flow.async_step_bindings()
        await self.flow.async_step_binding_home()
        f=await self.flow.async_step_binding_action({"group":"opening_manager_curtain","action":"edit"})
        choices=f["data_schema"][("opening",None)]
        self.assertFalse(any("cover.a" in v for v in choices.values()))
        key=next(k for k,v in choices.items() if "cover.b" in v)
        await self.flow.async_step_opening_select({"opening":key})
        self.inventory=inventory(ent("cover.b",id="new_identity",name="替换实体"))
        result=await self.flow.async_step_opening_edit(dict(entity="cover.b",name="新名称",include_overview=True,confirm=True))
        self.assertEqual(result["errors"]["base"],"binding_save_failed")
        self.assertEqual(self.backend.writes,0)
        self.assertEqual(self.editor.storage.snapshot.bindings,(old,))

    async def test_candidate_cannot_substitute_manual_vendor_sensor(self):
        await self.choose("contact","candidate","binary_sensor.a")
        result=await self.flow.async_step_opening_edit(dict(entity="sensor.vendor",name="柜门",
                purpose="cabinet",open_value="on",closed_value="off",include_overview=True,
                include_safety=False,confirm=True))
        self.assertEqual(result["errors"]["base"],"binding_save_failed")
        self.assertEqual(self.backend.writes,0)

    async def test_untrusted_registry_display_names_do_not_break_either_manager(self):
        self.inventory=inventory(
            ent("cover.a",name="  东窗帘\n ",device_class="curtain"),
            ent("binary_sensor.a",name=" \t门磁\r\n ",device_class="window"),
            ent("sensor.vendor",name="X"*300,capabilities={"options":["open","closed"]}),
            ent("sensor.blank",name=" \n ",capabilities={"options":["开着","关着"]}))
        f=await self.choose("curtain","edit","cover.a")
        self.assertEqual(f["step_id"],"opening_edit")
        self.assertIn(("name","东窗帘"),f["data_schema"])
        f=await self.choose("contact","edit","binary_sensor.a")
        self.assertEqual(f["step_id"],"opening_edit")
        self.assertIn(("name","门磁"),f["data_schema"])
        f=await self.choose("contact","edit","sensor.vendor")
        self.assertIn(("name","X"*256),f["data_schema"])
        f=await self.choose("contact","edit","sensor.blank")
        self.assertIn(("name","sensor.blank"),f["data_schema"])
        self.assertEqual(self.backend.writes,0)
