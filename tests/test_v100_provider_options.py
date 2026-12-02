import unittest
from types import SimpleNamespace as NS
from test_v100_utility_options import load_flow
from test_v100_binding_storage import Backend
from test_v100_provider_roles import inventory
from test_v100_discovery_scanner import ent
from nexora_menu_test.discovery.provider_editor import ProviderEditor
from nexora_menu_test.discovery.storage import BindingStorage
from nexora_menu_test.discovery.provider_roles import discover_provider_roles,GROUPS

CID="lights.living_ceiling"

class ProviderOptionsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.backend=Backend()
        self.inventory=inventory(ent("light.test",name="客厅吸顶灯",area_id="living"))
        async def sources(i):
            return discover_provider_roles(i)
        self.editor=ProviderEditor(BindingStorage(self.backend),lambda:self.inventory,sources)
        self.flow=load_flow()()
        self.flow.config_entry=NS(data={"independent_native_default":True},options={"other":"retain"})
        self.flow._binding_editor=lambda:self.editor
        self.flow._entity_selector=lambda domains,multiple:("entity",domains,multiple)

    async def enter(self):
        result=await self.flow.async_step_bindings()
        self.assertEqual(result["step_id"],"bindings")
        self.assertEqual((await self.flow.async_step_binding_lights())["step_id"],"binding_action")
        self.assertEqual(self.backend.writes,0)

    async def test_edit_requires_explicit_confirmation_and_preserves_options(self):
        await self.enter()
        form=await self.flow.async_step_binding_action({"action":"edit","group":CID})
        self.assertEqual(form["step_id"],"binding_edit")
        self.assertIn(("role_light",None),form["data_schema"])
        bad=await self.flow.async_step_binding_edit({"name":"测试灯","role_light":"light.test","confirm":False})
        self.assertEqual(bad["errors"]["base"],"binding_confirm_required")
        self.assertEqual(self.backend.writes,0)
        saved=await self.flow.async_step_binding_edit({"name":"测试灯","role_light":"light.test","confirm":True})
        self.assertEqual(saved["data"],self.flow.config_entry.options)
        self.assertEqual(self.backend.writes,1)
        self.assertEqual(self.editor.storage.snapshot.active(GROUPS[CID].target).name,"测试灯")

    async def test_candidate_has_review_screen_before_commit(self):
        await self.enter()
        form=await self.flow.async_step_binding_action({"action":"candidate","group":CID})
        self.assertEqual(form["step_id"],"binding_candidate")
        form=await self.flow.async_step_binding_candidate({"candidate":"0"})
        self.assertEqual(form["step_id"],"binding_confirm")
        self.assertIn("light.test",form["description_placeholders"]["mapping"])
        self.assertEqual(self.backend.writes,0)
        await self.flow.async_step_binding_confirm({"confirm":True})
        self.assertEqual(self.backend.writes,1)

    async def test_exclude_restore_confirmation(self):
        await self.enter()
        form=await self.flow.async_step_binding_action({"action":"exclude","group":CID})
        self.assertEqual(form["step_id"],"binding_decision")
        await self.flow.async_step_binding_decision({"confirm":True})
        self.assertEqual(self.backend.writes,1)
        self.flow._binding_view=await self.editor.async_open()
        await self.flow.async_step_binding_action({"action":"restore","group":CID})
        await self.flow.async_step_binding_decision({"confirm":True})
        self.assertEqual(self.backend.writes,2)
        self.assertIsNone(self.editor.storage.snapshot.get(GROUPS[CID].target))

    async def test_rc_no_legacy_import_entry_or_handler(self):
        root=await self.flow.async_step_bindings()
        self.assertNotIn("binding_maintenance",root["menu_options"])
        self.assertFalse(hasattr(self.flow,"async_step_binding_import_start"))
        self.assertFalse(hasattr(self.flow,"async_step_binding_import"))
        self.assertFalse(hasattr(self.editor,"async_import"))
        self.assertEqual(await self.flow.async_step_binding_maintenance(),{"reason":"binding_unavailable"})
        self.assertEqual(self.backend.writes,0)

    async def test_same_name_candidates_have_distinguishable_labels(self):
        self.inventory=inventory(ent("light.a",name="客厅吸顶灯",area_id="living"),
                                 ent("light.b",name="客厅吸顶灯",area_id="living"))
        await self.enter()
        form=await self.flow.async_step_binding_action({"action":"candidate","group":CID})
        labels=form["data_schema"][("candidate",None)]
        self.assertEqual(len(labels),2)
        self.assertIn("light.a",labels["0"])
        self.assertIn("light.b",labels["1"])
        self.assertEqual(self.backend.writes,0)

    async def test_rc_discovery_skip_reasons_remain_visible(self):
        from dataclasses import replace
        from nexora_menu_test.discovery.provider_roles import proposal
        from nexora_menu_test.core.bindings import EntityRef,BindingOrigin
        async def sources(i):
            result=discover_provider_roles(i)
            invalid=proposal("home.lid",{"contact":(EntityRef("binary_sensor.missing"),)},
                             BindingOrigin.ADAPTER,options=(("invert_contact",True),))
            return replace(result,proposals=(invalid,))
        self.editor._sources=sources
        await self.enter()
        form=await self.flow.async_step_binding_review_start()
        self.assertEqual(form["step_id"],"binding_review_empty")
        self.assertIn("missing_entity contact binary_sensor.missing",form["description_placeholders"]["details"])
        self.assertEqual(self.backend.writes,0)

    async def test_rc_discovery_preserves_existing_manual_mapping(self):
        await self.enter()
        await self.flow.async_step_binding_action({"action":"edit","group":CID})
        await self.flow.async_step_binding_edit({"name":"保留名称","role_light":"light.test","confirm":True})
        view=await self.editor.async_open()
        before=view.snapshot.active(GROUPS[CID].target)
        self.assertIsNotNone(before)
        form=await self.flow.async_step_binding_review_start()
        self.assertEqual(form["step_id"],"binding_review")
        await self.flow.async_step_binding_review({"confirm":True})
        self.assertEqual(self.editor.storage.snapshot.active(GROUPS[CID].target),before)
        self.assertEqual(self.backend.writes,2)

    async def test_alpha9_retire_history_is_confirmed_and_rechecks_source(self):
        from dataclasses import replace
        from nexora_menu_test.core.bindings import BindingOrigin,BindingDisposition,BindingSnapshot,EntityRef
        from nexora_menu_test.discovery.provider_roles import proposal
        from nexora_menu_test.discovery.storage import encode
        from nexora_menu_test.providers.utilities.history_audit import AuditReport
        b=replace(proposal("utility.e.j",{"balance":(EntityRef("sensor.balance"),),
            "history":(EntityRef("sensor.luxe_utility_electricity_jinghuafu"),)},BindingOrigin.CONFIRMED),
            disposition=BindingDisposition.ACTIVE)
        self.backend.data=encode(BindingSnapshot(1,(b,)))
        self.flow.config_entry=NS(data={"independent_native_default":True},
            options={"history_sgcc_primary":"1234","other":"keep"})
        self.flow._binding_view=await self.editor.async_open()
        ready=True
        async def preview(config):
            return (AuditReport("h.j","source_ready" if ready else "source_error","unavailable"),)
        self.flow._history_preview=preview
        form=await self.flow.async_step_binding_retire_start()
        self.assertEqual(form["step_id"],"retire_history")
        self.assertIn("sensor.luxe_utility_electricity_jinghuafu",form["description_placeholders"]["roles"])
        self.assertEqual(self.backend.writes,0)
        denied=await self.flow.async_step_retire_history({"confirm":False})
        self.assertEqual(denied["errors"]["base"],"binding_confirm_required")
        ready=False
        denied=await self.flow.async_step_retire_history({"confirm":True})
        self.assertEqual(denied["errors"]["base"],"binding_save_failed")
        self.assertEqual(self.backend.writes,0)
        ready=True
        result=await self.flow.async_step_retire_history({"confirm":True})
        self.assertEqual(result["data"],self.flow.config_entry.options)
        self.assertEqual(self.backend.writes,1)
        self.assertEqual(self.editor.storage.snapshot.bindings[0].entities_for("balance"),b.entities_for("balance"))
        self.assertFalse(self.editor.storage.snapshot.bindings[0].entities_for("history"))

    async def test_rc_normal_discovery_uses_only_current_inventory(self):
        calls=[]
        async def sources(i):
            calls.append(i)
            return discover_provider_roles(i)
        self.editor._sources=sources
        await self.enter()
        await self.flow.async_step_binding_review_start()
        self.assertEqual(len(calls),2)
        self.assertFalse(hasattr(self.editor,"_migration_sources"))
        self.assertEqual(self.backend.writes,0)

    async def test_beta_batch_review_requires_confirmation_and_is_idempotent(self):
        await self.enter()
        preview=await self.flow.async_step_binding_review_start()
        self.assertEqual(preview["step_id"],"binding_review")
        self.assertIn("light.test",preview["description_placeholders"]["mapping"])
        self.assertEqual(self.backend.writes,0)
        bad=await self.flow.async_step_binding_review({"confirm":False})
        self.assertEqual(bad["errors"]["base"],"binding_confirm_required")
        self.assertEqual(self.backend.writes,0)
        await self.flow.async_step_binding_review({"confirm":True})
        self.assertEqual(self.backend.writes,1)
        empty=await self.flow.async_step_binding_review_start()
        self.assertEqual(empty["step_id"],"binding_review_empty")
        self.assertEqual(empty["description_placeholders"]["count"],"0")
        await self.flow.async_step_binding_review_empty({})
        self.assertEqual(self.backend.writes,1)

    async def test_beta_categories_partition_groups_and_localize_statuses(self):
        from nexora_menu_test.binding_labels import group_choices
        await self.enter()
        seen=set()
        for category in ("utility","lights","appliance","home"):
            result=await getattr(self.flow,"async_step_binding_"+category)()
            choices=result["data_schema"][("group",None)]
            self.assertTrue(choices)
            self.assertFalse(seen.intersection(choices))
            seen.update(choices)
            self.assertTrue(all(k not in v for k,v in choices.items()))
        self.assertEqual(seen,set(GROUPS))
        choices=group_choices(self.flow._binding_view,"lights",True)
        self.assertIn("待确认",choices[CID])
        self.assertIn("未配置",choices["lights.living_spot"])
        self.flow.hass=NS(config=NS(language="en"))
        result=await self.flow.async_step_binding_lights()
        self.assertIn("Candidate",result["data_schema"][("group",None)][CID])
        self.assertEqual(result["data_schema"][("action","edit")]["edit"],"Manual binding")
        bad=await self.flow.async_step_binding_action({"action":"edit","group":"utility.g"})
        self.assertEqual(bad["errors"]["base"],"binding_invalid")
        self.assertEqual(self.backend.writes,0)

    async def test_beta_maintenance_only_offers_retirement_when_old_binding_exists(self):
        await self.enter()
        self.assertEqual(await self.flow.async_step_binding_maintenance(),{"reason":"binding_unavailable"})
        from dataclasses import replace
        from nexora_menu_test.core.bindings import BindingOrigin,BindingDisposition,BindingSnapshot,EntityRef
        from nexora_menu_test.discovery.provider_roles import proposal
        from nexora_menu_test.discovery.storage import encode
        b=replace(proposal("utility.e.j",{"balance":(EntityRef("sensor.balance"),),
            "history":(EntityRef("sensor.luxe_utility_electricity_jinghuafu"),)},BindingOrigin.CONFIRMED),
            disposition=BindingDisposition.ACTIVE)
        self.backend.data=encode(BindingSnapshot(1,(b,)))
        # An already-loaded editor deliberately keeps its authoritative
        # in-memory snapshot. Simulate restarting after seeding the disk
        # instead of expecting an out-of-band mutation to become visible.
        await self.flow.async_step_bindings()
        self.assertEqual(self.flow._binding_view.snapshot.revision,0)
        self.editor=ProviderEditor(BindingStorage(self.backend),
                                   lambda:self.inventory,self.editor._sources)
        await self.flow.async_step_bindings()
        self.assertEqual(self.flow._binding_view.snapshot,BindingSnapshot(1,(b,)))
        form=await self.flow.async_step_binding_maintenance()
        self.assertEqual(form["menu_options"],["binding_retire_start"])
        self.assertEqual(self.backend.writes,0)

    async def test_beta_group_status_bound_excluded_and_ambiguous(self):
        from nexora_menu_test.binding_labels import group_choices
        await self.enter()
        await self.flow.async_step_binding_action({"action":"edit","group":CID})
        await self.flow.async_step_binding_edit({"name":"自定义灯","role_light":"light.test","confirm":True})
        view=await self.editor.async_open()
        self.assertIn("已绑定",group_choices(view,"lights",True)[CID])
        self.assertIn("自定义灯",group_choices(view,"lights",True)[CID])
        await self.editor.async_exclude(view,CID)
        view=await self.editor.async_open()
        self.assertIn("已排除",group_choices(view,"lights",True)[CID])
        self.inventory=inventory(ent("light.a",name="客厅射灯",area_id="living"),
                                 ent("light.b",name="客厅射灯",area_id="living"))
        view=await self.editor.async_open()
        self.assertIn("存在歧义",group_choices(view,"lights",True)["lights.living_spot"])
