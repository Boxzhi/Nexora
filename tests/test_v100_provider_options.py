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
        self.assertFalse(hasattr(self.flow,"async_step_binding_maintenance"))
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
            invalid=proposal("home.lid",{"contact":(EntityRef("sensor.missing"),)},
                             BindingOrigin.ADAPTER,options=(("invert_contact",True),))
            return replace(result,proposals=(invalid,))
        self.editor._sources=sources
        await self.enter()
        form=await self.flow.async_step_binding_review_start()
        self.assertEqual(form["step_id"],"binding_review_empty")
        self.assertIn("missing_entity contact sensor.missing",form["description_placeholders"]["details"])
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

    async def test_rc_history_settings_verify_without_touching_saved_bindings(self):
        from dataclasses import replace
        from nexora_menu_test.core.bindings import BindingOrigin,BindingDisposition,BindingSnapshot,EntityRef
        from nexora_menu_test.discovery.provider_roles import proposal
        from nexora_menu_test.discovery.storage import encode
        from nexora_menu_test.providers.utilities.history_audit import AuditReport
        b=replace(proposal("utility.e.j",{"balance":(EntityRef("sensor.balance"),),
            "history":(EntityRef("sensor.luxe_utility_electricity_jinghuafu"),)},BindingOrigin.CONFIRMED),
            disposition=BindingDisposition.ACTIVE)
        self.backend.data=encode(BindingSnapshot(1,(b,)))
        before=self.backend.data
        self.flow.config_entry=NS(data={"primary_label":"Home"},
            options={"history_sgcc_primary":"1234","other":"keep"})
        async def preview(config):
            return (AuditReport("h.j","source_ready"),)
        self.flow._history_preview=preview
        await self.flow.async_step_history()
        result=await self.flow.async_step_history_config({"history_sgcc_primary":"1234"})
        self.assertEqual(result["step_id"],"history_result")
        self.assertEqual(await self.flow.async_step_history_result({}),{"reason":"history_unchanged"})
        self.assertEqual(self.editor.storage.snapshot,BindingSnapshot(1,(b,)))
        self.assertEqual(self.backend.data,before)
        self.assertEqual(self.backend.writes,0)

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
        self.assertEqual(await self.flow.async_step_binding_review_empty({}),{"reason":"binding_review_unchanged"})
        self.assertEqual(self.backend.writes,1)
        self.assertEqual(self.flow.config_entry.options,{"other":"retain"})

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
        self.assertEqual(seen,set(GROUPS)|{"opening_manager_curtain","opening_manager_contact"})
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

    async def test_rc_binding_menu_has_no_maintenance_even_with_old_role(self):
        from dataclasses import replace
        from nexora_menu_test.core.bindings import BindingOrigin,BindingDisposition,BindingSnapshot,EntityRef
        from nexora_menu_test.discovery.provider_roles import proposal
        from nexora_menu_test.discovery.storage import encode
        b=replace(proposal("utility.e.j",{"balance":(EntityRef("sensor.balance"),),
            "history":(EntityRef("sensor.luxe_utility_electricity_jinghuafu"),)},BindingOrigin.CONFIRMED),
            disposition=BindingDisposition.ACTIVE)
        self.backend.data=encode(BindingSnapshot(1,(b,)))
        result=await self.flow.async_step_bindings()
        self.assertEqual(result["menu_options"],["binding_utility","binding_lights",
            "binding_appliance","binding_home","binding_review_start"])
        self.assertFalse(hasattr(self.flow,"async_step_binding_retire_start"))
        self.assertFalse(hasattr(self.flow,"async_step_retire_history"))
        self.assertEqual(self.editor.storage.snapshot,BindingSnapshot(1,(b,)))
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

    async def test_rc1_manual_retry_retains_reviewed_fields_without_saving(self):
        await self.enter()
        await self.flow.async_step_binding_action({"action":"edit","group":CID})
        result=await self.flow.async_step_binding_edit({"name":"新名称","role_light":"light.test","confirm":False})
        self.assertEqual(result["errors"]["base"],"binding_confirm_required")
        self.assertIn(("name","新名称"),result["data_schema"])
        self.assertIn(("role_light","light.test"),result["data_schema"])
        self.assertIn(("confirm",False),result["data_schema"])
        self.assertEqual(self.backend.writes,0)
        result=await self.flow.async_step_binding_edit({"name":"新名称","role_light":"light.missing","confirm":True})
        self.assertEqual(result["errors"]["base"],"binding_save_failed")
        self.assertIn(("name","新名称"),result["data_schema"])
        self.assertNotIn(("role_light","light.missing"),result["data_schema"])
        self.assertEqual(self.backend.writes,0)
        await self.flow.async_step_binding_edit({"name":"新名称","role_light":"light.test","confirm":True})
        self.assertEqual(self.backend.writes,1)
        self.flow._binding_view=await self.editor.async_open()
        result=await self.flow.async_step_binding_edit({"name":"新名称","role_light":"","confirm":False})
        self.assertIn(("role_light",None),result["data_schema"])
        self.assertNotIn(("role_light","light.test"),result["data_schema"])
        self.assertEqual(self.backend.writes,1)

    async def test_rc1_group_health_labels_keep_saved_decisions_and_fixed_order(self):
        from dataclasses import replace
        from nexora_menu_test.binding_labels import group_choices
        await self.enter()
        await self.flow.async_step_binding_action({"action":"edit","group":CID})
        await self.flow.async_step_binding_edit({"name":"自定义灯","role_light":"light.test","confirm":True})
        before=self.editor.storage.snapshot
        inv=self.inventory
        for current,zh_fragment,en_fragment in (
            (replace(inv,entities=tuple(replace(e,available=False) for e in inv.entities)),"实体暂不可用","Entities temporarily unavailable"),
            (replace(inv,entities=tuple(replace(e,disabled=True) for e in inv.entities)),"实体待修复","References need review"),
            (replace(inv,entities=()),"实体待修复","References need review"),
            (replace(inv,entities=tuple(replace(e,ref=replace(e.ref,entity_id="light.renamed"),available=True) for e in inv.entities)),None,None),
        ):
            self.inventory=current
            view=await self.editor.async_open()
            zh=group_choices(view,"lights",True)
            en=group_choices(view,"lights",False)
            expected=[k for k in GROUPS if k.startswith("lights.")]
            self.assertEqual(list(zh),expected)
            self.assertEqual(list(en),expected)
            self.assertTrue(zh[CID].endswith("（已绑定）"),zh[CID])
            self.assertTrue(en[CID].endswith(" (Bound)"),en[CID])
            self.assertIn("自定义灯",zh[CID])
            if zh_fragment:
                self.assertIn(zh_fragment,zh[CID])
                self.assertIn(en_fragment,en[CID])
            else:
                self.assertNotIn("实体待修复",zh[CID])
                self.assertNotIn("实体暂不可用",zh[CID])
            self.assertEqual(self.editor.storage.snapshot,before)
        self.assertEqual(self.backend.writes,1)

    async def test_rc1_all_config_forms_and_83_group_selectors_are_localized_read_only(self):
        import json
        import ast
        from collections import Counter
        from pathlib import Path
        from string import Formatter
        from copy import deepcopy
        from nexora_menu_test.runtime_mode import BASIC_KEYS
        from nexora_menu_test.providers.utilities.history_audit import AuditReport
        root=Path(__file__).resolve().parents[1]/"custom_components"/"nexora"
        strings=json.loads((root/"strings.json").read_text(encoding="utf-8"))
        en=json.loads((root/"translations"/"en.json").read_text(encoding="utf-8"))
        zh=json.loads((root/"translations"/"zh-Hans.json").read_text(encoding="utf-8"))
        self.assertEqual(strings,en)
        def fields(value):
            return {name for _,name,_,_ in Formatter().parse(value) if name is not None}
        def structure(a,b):
            if isinstance(a,dict):
                self.assertEqual(set(a),set(b))
                for k in a:
                    structure(a[k],b[k])
            else:
                self.assertIsInstance(b,str)
                self.assertTrue(a.strip() and b.strip())
                self.assertEqual(fields(a),fields(b))
        structure(en,zh)
        # All literal error/abort keys of the active flow must be translated.
        code=ast.parse((root/"config_flow.py").read_text(encoding="utf-8"))
        for cls in (n for n in code.body if isinstance(n,ast.ClassDef)):
            section="config" if cls.name=="ConfigFlow" else "options"
            for node in ast.walk(cls):
                if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr=="async_abort":
                    for kw in node.keywords:
                        if kw.arg=="reason" and isinstance(kw.value,ast.Constant):
                            self.assertIn(kw.value.value,en[section]["abort"])
                if isinstance(node,ast.Assign) and isinstance(node.value,ast.Constant):
                    for target in node.targets:
                        if isinstance(target,ast.Subscript) and isinstance(target.value,ast.Name) and target.value.id=="errors":
                            self.assertIn(node.value.value,en[section]["error"])
        self.assertEqual(Counter(cid.split(".",1)[0] for cid in GROUPS),
                         {"utility":4,"lights":15,"appliance":7,"home":57})
        roles={"role_"+role for spec in GROUPS.values() for role,_ in spec.domains}
        self.assertEqual(set(en["options"]["step"]["binding_edit"]["data"]),
                         roles|{"name","confirm","sensor_kind","e1_label","e2_label"})
        for language,labels in (("zh-Hans",zh),("en",en)):
            with self.subTest(language=language):
                self.flow.hass=NS(config=NS(language=language),
                                  data={},states=NS(get=lambda eid:None))
                self.flow.config_entry=NS(entry_id="entry",
                    data={"fallback_agent":"conversation.home_assistant","primary_label":"House A",
                          "secondary_label":"House B","secondary":""},
                    options={"history_sgcc_primary":"1234","other":"retain","native_lights":True})
                self.inventory=inventory(ent("light.test",name="客厅吸顶灯",area_id="living"))
                before=deepcopy(self.flow.config_entry.options)
                seen=set()
                def check(form,section="options",*,dynamic=False):
                    self.assertNotIn("data",form)
                    sid=form["step_id"]
                    entry=labels[section]["step"][sid]
                    seen.add((section,sid))
                    if "menu_options" in form:
                        self.assertEqual(form["menu_options"],list(entry["menu_options"]))
                    else:
                        keys={k for k,_ in form["data_schema"]}
                        declared=set(entry.get("data",{}))
                        if dynamic:
                            self.assertLessEqual(keys,declared)
                        else:
                            self.assertEqual(keys,declared)
                    self.assertEqual(set(form.get("description_placeholders",{})),
                                     fields(entry.get("description","")))
                initial=load_flow(initial=True)()
                initial.hass=self.flow.hass
                initial._async_current_entries=lambda:()
                check(await initial.async_step_user(),"config")
                check(await self.flow.async_step_init())
                check(await self.flow.async_step_basic())
                check(await self.flow.async_step_bindings())
                for category in ("utility","lights","appliance","home"):
                    form=await getattr(self.flow,"async_step_binding_"+category)()
                    check(form)
                    choices=form["data_schema"][("group",None)]
                    expected=[k for k in GROUPS if k.startswith(category+".")]
                    self.assertEqual(list(choices),expected+(["opening_manager_curtain","opening_manager_contact"] if category=="home" else []))
                    for cid in expected:
                        form=await self.flow.async_step_binding_action({"group":cid,"action":"edit"})
                        check(form,dynamic=True)
                        spec=GROUPS[cid]
                        schema=form["data_schema"]
                        expected_fields={"name","confirm"}|{"role_"+r for r,_ in spec.domains}
                        if cid.startswith("home.presence."):
                            expected_fields.add("sensor_kind")
                        if cid=="home.utility":
                            expected_fields.update(("e1_label","e2_label"))
                        self.assertEqual({k for k,_ in schema},expected_fields,cid)
                        self.assertIn(("confirm",False),schema)
                        for role,domain in spec.domains:
                            self.assertEqual(schema[("role_"+role,None)],
                                ("entity",domain.split("|"),role in spec.multiple),cid)
                self.inventory=inventory(ent("cover.test",name="窗帘",device_class="curtain"),
                                         ent("binary_sensor.contact",name="接触传感器",device_class="opening"),
                                         ent("light.test",name="客厅吸顶灯",area_id="living"))
                await self.flow.async_step_bindings()
                check(await self.flow.async_step_binding_home())
                check(await self.flow.async_step_binding_action({"group":"opening_manager_contact","action":"candidate"}))
                choices=(await self.flow.async_step_opening_select())["data_schema"][("opening",None)]
                key=next(iter(choices))
                check(await self.flow.async_step_opening_select({"opening":key}))
                check(await self.flow.async_step_binding_action({"group":"opening_manager_contact","action":"exclude"}))
                check(await self.flow.async_step_opening_select({"opening":key}))
                check(await self.flow.async_step_binding_lights())
                check(await self.flow.async_step_binding_action({"group":CID,"action":"candidate"}))
                check(await self.flow.async_step_binding_candidate({"candidate":"0"}))
                check(await self.flow.async_step_binding_action({"group":CID,"action":"exclude"}))
                check(await self.flow.async_step_binding_review_start())
                self.inventory=inventory()
                check(await self.flow.async_step_binding_review_start())
                self.assertEqual(await self.flow.async_step_binding_review_empty({}),
                                 {"reason":"binding_review_unchanged"})
                async def preview(config):
                    return (AuditReport("h.j","source_error"),)
                self.flow._history_preview=preview
                check(await self.flow.async_step_history())
                check(await self.flow.async_step_history_config({"history_sgcc_primary":"5678"}))
                check(await self.flow.async_step_history_config({"history_sgcc_primary":"1234"}))
                self.assertEqual(await self.flow.async_step_history_result({}),{"reason":"history_unchanged"})
                api=self.flow.async_step_runtime_diagnostics.__func__.__globals__["conversation"]
                original=api.async_get_agent
                try:
                    api.async_get_agent=lambda hass,aid:NS(performance_snapshot=lambda:{"stages":{},"failures":{}})
                    check(await self.flow.async_step_runtime_diagnostics())
                    self.assertEqual(await self.flow.async_step_runtime_diagnostics({}),{"reason":"diagnostics_finished"})
                finally:
                    api.async_get_agent=original
                self.assertEqual(seen,{("config","user")}|{("options",k) for k in labels["options"]["step"]})
                self.assertEqual(self.flow.config_entry.options,before)
                self.assertEqual(self.backend.writes,0)
                self.assertEqual(self.editor.storage.snapshot.revision,0)
        print("RC1_CONFIG_FORM_MATRIX=83 groups x 2 languages; all translated steps; zero writes")

    async def test_rc1_two_binding_forms_cannot_overwrite_newer_saved_mapping(self):
        from copy import deepcopy
        await self.enter()
        await self.flow.async_step_binding_action({"group":CID,"action":"candidate"})
        await self.flow.async_step_binding_candidate({"candidate":"0"})
        original=self.flow
        other=load_flow()()
        other.config_entry=original.config_entry
        other._binding_editor=lambda:self.editor
        other._entity_selector=original._entity_selector
        await other.async_step_bindings()
        await other.async_step_binding_lights()
        await other.async_step_binding_action({"group":CID,"action":"edit"})
        result=await other.async_step_binding_edit({"name":"最新确认的灯具","role_light":"light.test","confirm":True})
        self.assertEqual(result["data"],other.config_entry.options)
        before=self.editor.storage.snapshot
        raw=deepcopy(self.backend.data)
        rejected=await original.async_step_binding_confirm({"confirm":True})
        self.assertEqual(rejected["errors"]["base"],"binding_save_failed")
        self.assertNotIn("data",rejected)
        self.assertEqual(self.editor.storage.snapshot,before)
        self.assertEqual(self.backend.data,raw)
        self.assertEqual(self.backend.writes,1)
