"""Exercise the actual option form with HA-free doubles."""
import importlib.util
import test_menu
import sys
import unittest
from pathlib import Path
from types import ModuleType,SimpleNamespace as NS
from unittest.mock import patch

def load_flow(*,initial=False):
    vol=ModuleType("voluptuous")
    vol.Required=lambda key,default=None:(key,default)
    vol.Optional=vol.Required
    vol.Schema=lambda fields:fields
    vol.In=lambda choices:choices
    ha=ModuleType("homeassistant")
    ce=ModuleType("homeassistant.config_entries")
    class ConfigFlow:
        def __init_subclass__(cls,**kwargs):
            super().__init_subclass__()
    class OptionsFlow:
        def async_create_entry(self,**kwargs):
            return kwargs
        def async_abort(self,**kwargs):
            return kwargs
        def async_show_form(self,**kwargs):
            return kwargs
        def async_show_menu(self,**kwargs):
            return kwargs
    ConfigFlow.async_create_entry=OptionsFlow.async_create_entry
    ConfigFlow.async_abort=OptionsFlow.async_abort
    ConfigFlow.async_show_form=OptionsFlow.async_show_form
    ce.ConfigFlow,ce.OptionsFlow=ConfigFlow,OptionsFlow
    ha.config_entries=ce
    components=ModuleType("homeassistant.components")
    components.conversation=NS(DATA_COMPONENT="conversation",
        get_agent_manager=lambda hass:NS(async_get_agent_info=lambda:()),
        async_get_agent=lambda hass,aid:object() if aid=="conversation.home_assistant" else None)
    ha.components=components
    path=Path(__file__).resolve().parents[1]/"custom_components/nexora/config_flow.py"
    spec=importlib.util.spec_from_file_location("nexora_menu_test.config_flow",path)
    mod=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,{"voluptuous":vol,"homeassistant":ha,"homeassistant.config_entries":ce,"homeassistant.components":components}):
        spec.loader.exec_module(mod)
    cls=mod.ConfigFlow if initial else mod.NexoraOptionsFlow
    # Default HA-free environment for the menu and loaded agent list.
    cls.hass=NS(data={},states=NS(get=lambda eid:None),config=NS(language="zh-Hans"))
    return cls

class NativeOptions(unittest.IsolatedAsyncioTestCase):
    async def test_rc_single_runtime_ignores_obsolete_mode_flags(self):
        from nexora_menu_test.runtime_mode import effective_settings
        for data,options in (({},{}),({},{"native_lights":True,"other":"keep"}),
            ({"independent_native_default":True},{"independent_native":False}),
            ({},{"independent_native":"true"})):
            flow=load_flow()()
            flow.config_entry=NS(data={**data,"primary_label":"原账户"},options=options)
            before=dict(options)
            for submitted in (None,{"manage_bindings":True},{"independent_native":True}):
                form=await flow.async_step_init(submitted)
                self.assertEqual(form["menu_options"],["basic","bindings","history","runtime_diagnostics"])
                self.assertNotIn("data",form)
            self.assertEqual(effective_settings(flow.config_entry)["primary_label"],"原账户")
            self.assertEqual(flow.config_entry.options,before)

    async def test_new_install_defaults_to_native_and_no_rollback_switch(self):
        from nexora_menu_test.runtime_mode import native_options,effective_settings
        flow=load_flow()()
        flow.config_entry=NS(data={"primary_label":"原账户"},
                             options={"native_lights":False,"other":"keep"})
        form=await flow.async_step_init()
        self.assertEqual(form["step_id"],"init")
        self.assertEqual(form["menu_options"],["basic","bindings","history","runtime_diagnostics"])
        bad=await flow.async_step_init({"independent_native":False})
        self.assertEqual(bad["step_id"],"init")
        self.assertNotIn("data",bad)
        self.assertEqual(native_options(flow.config_entry.options),{"other":"keep"})
        self.assertEqual(effective_settings(flow.config_entry)["primary_label"],"原账户")

    async def test_beta2_options_override_data_without_cutover_dependency(self):
        from nexora_menu_test.runtime_mode import effective_settings,validate_setup_settings
        entry=NS(entry_id="entry",data={"fallback_agent":"old","primary_label":"old",
            "independent_native_default":True},options={"independent_native":True,
            "fallback_agent":"new","primary_label":"new","history_sgcc_primary":"1234","other":"keep"})
        before=dict(entry.options)
        result=validate_setup_settings(effective_settings(entry),entry.entry_id)
        self.assertEqual((result["fallback_agent"],result["primary_label"]),("new","new"))
        self.assertEqual(entry.options,before)

    async def test_native_basic_and_history_have_separate_entries(self):
        flow=load_flow()()
        flow.config_entry=NS(entry_id="entry",data={"independent_native_default":True,"primary_label":"主账户"},
                             options={"native_lights":True,"history_crcgas":True,"other":"keep"})
        form=await flow.async_step_basic()
        self.assertEqual(form["step_id"],"basic")
        self.assertIn(("primary_label","主账户"),form["data_schema"])
        from unittest.mock import AsyncMock
        from nexora_menu_test.core.bindings import BindingSnapshot
        view=NS(preview=NS(proposals=()),snapshot=BindingSnapshot(0,()))
        editor=NS(async_open=AsyncMock(return_value=view))
        flow._binding_editor=lambda:editor
        form=await flow.async_step_history()
        self.assertEqual(form["step_id"],"history_config")
        self.assertEqual(flow._history_base,flow.config_entry.options)
        self.assertIn(("history_crcgas",True),form["data_schema"])

    async def test_native_basic_save_preserves_sources_and_rejects_self_or_stale_review(self):
        flow=load_flow()()
        flow.config_entry=NS(entry_id="entry",data={"independent_native_default":True,
            "primary_label":"原账户","fallback_agent":"old"},
            options={"history_sgcc_primary":"1234","other":"keep","native_lights":True})
        api=flow.async_step_basic.__func__.__globals__["conversation"]
        api.async_get_agent=lambda hass,aid:object() if aid in ("new","entry") else None
        from nexora_menu_test.runtime_mode import effective_settings
        await flow.async_step_basic()
        values={"fallback_agent":"new","primary_label":"新账户","secondary_label":"第二账户","secondary":""}
        bad=await flow.async_step_basic({**values,"fallback_agent":"entry"})
        self.assertEqual(bad["errors"]["fallback_agent"],"invalid_agent")
        bad=await flow.async_step_basic({**values,"primary_label":""})
        self.assertEqual(bad["errors"]["base"],"invalid_label")
        flow.config_entry.options["other"]="changed"
        bad=await flow.async_step_basic(values)
        self.assertEqual(bad["errors"]["base"],"settings_changed")
        await flow.async_step_basic()
        saved=await flow.async_step_basic(values)
        self.assertEqual(saved["data"],{**values,"history_sgcc_primary":"1234","other":"changed"})
        flow.config_entry.options=saved["data"]
        self.assertEqual(effective_settings(flow.config_entry)["fallback_agent"],"new")
        self.assertEqual(effective_settings(flow.config_entry)["primary_label"],"新账户")

    async def test_beta_new_install_initial_flow_no_binding_or_history_required(self):
        flow=load_flow(initial=True)()
        flow._async_current_entries=lambda:()
        api=flow.async_step_user.__func__.__globals__["conversation"]
        api.async_get_agent=lambda hass,aid:object() if aid=="conversation.home_assistant" else None
        form=await flow.async_step_user()
        self.assertEqual(form["step_id"],"user")
        form=await flow.async_step_user({"fallback_agent":"bad","primary_label":"Home"})
        self.assertEqual(form["errors"]["fallback_agent"],"invalid_agent")
        self.assertNotIn("bad",form["data_schema"][("fallback_agent","conversation.home_assistant")])
        form=await flow.async_step_user({"primary_label":123})
        self.assertEqual(form["errors"]["base"],"invalid_label")
        result=await flow.async_step_user({"fallback_agent":"conversation.home_assistant","primary_label":" Home "})
        self.assertEqual(result["data"],{"fallback_agent":"conversation.home_assistant",
            "primary_label":"Home","secondary_label":"第二账户","secondary":""})
        flow._async_current_entries=lambda:(object(),)
        self.assertEqual(await flow.async_step_user(),{"reason":"already_configured"})

    async def test_beta_agent_picker_includes_both_agent_kinds_and_excludes_self(self):
        flow=load_flow()()
        flow.config_entry=NS(entry_id="entry",data={"independent_native_default":True,
            "fallback_agent":"missing","primary_label":"京华府"},options={})
        flow.hass=NS(data={"conversation":NS(entities=(
            NS(entity_id="conversation.ai",name="AI"),
            NS(entity_id="conversation.other",name="Other")))},
            states=NS(get=lambda eid:NS(name="Shared AI")),config=NS(language="zh-Hans"))
        api=flow.async_step_basic.__func__.__globals__["conversation"]
        api.get_agent_manager=lambda hass:NS(async_get_agent_info=lambda:(
            NS(id="entry",name="Nexora"),NS(id="legacy",name="Legacy AI")))
        api.async_get_agent=lambda hass,aid:object() if aid!="missing" and aid!="bad" else None
        form=await flow.async_step_basic()
        choices=form["data_schema"][("fallback_agent","missing")]
        self.assertEqual(set(choices),{"conversation.ai","conversation.other","legacy","missing","conversation.home_assistant"})
        self.assertIn("当前不可用",choices["missing"])
        self.assertIn("conversation.ai",choices["conversation.ai"])
        self.assertIn("conversation.other",choices["conversation.other"])
        values={"fallback_agent":"missing","primary_label":"新账户","secondary_label":"第二账户","secondary":""}
        saved=await flow.async_step_basic(values)
        self.assertEqual(saved["data"]["fallback_agent"],"missing")
        bad=await flow.async_step_basic({**values,"fallback_agent":"bad"})
        self.assertEqual(bad["errors"]["fallback_agent"],"invalid_agent")
        self.assertNotIn("bad",bad["data_schema"][("fallback_agent","missing")])

    async def test_rc_setup_settings_validation_without_mode_marker(self):
        from nexora_menu_test.runtime_mode import validate_setup_settings
        good={"fallback_agent":"conversation.home_assistant","primary_label":"Home"}
        self.assertEqual(validate_setup_settings(good,"entry"),good)
        for override in ({"fallback_agent":""},{"fallback_agent":"entry"},
                         {"primary_label":""},{"primary_label":3},{"secondary_label":None},
                         {"secondary":"a"*41}):
            with self.assertRaises(ValueError):
                validate_setup_settings({**good,**override},"entry")

    async def test_beta_diagnostics_page_is_read_only(self):
        flow=load_flow()()
        flow.config_entry=NS(entry_id="entry",data={"independent_native_default":True},options={"other":"keep"})
        api=flow.async_step_runtime_diagnostics.__func__.__globals__["conversation"]
        api.async_get_agent=lambda hass,aid:None
        self.assertEqual(await flow.async_step_runtime_diagnostics(),{"reason":"diagnostics_unavailable"})
        api.async_get_agent=lambda hass,aid:NS(performance_snapshot=lambda:{"stages":{
            "request:completed":{"count":1,"total_ms":200,"max_ms":200,"average_ms":200,"over_1000ms":0}},"failures":{}})
        form=await flow.async_step_runtime_diagnostics()
        self.assertEqual(form["step_id"],"runtime_diagnostics")
        self.assertIn("完整请求",form["description_placeholders"]["report"])
        self.assertEqual(await flow.async_step_runtime_diagnostics({}),{"reason":"diagnostics_finished"})
        self.assertEqual(flow.config_entry.options,{"other":"keep"})

    async def test_rc1_diagnostics_form_order_and_read_only_completion(self):
        from copy import deepcopy
        row={"count":1,"total_ms":200,"average_ms":200,"max_ms":200,"over_1000ms":0}
        snapshot={"stages":{"native_execute:completed":row,"request:completed":row},
                  "failures":{"native_exception":0,"history_error":1}}
        before=deepcopy(snapshot)
        for language,prefix,exception in (("zh-Hans","完整请求 · 完成","历史读取异常：1"),
                                         ("en","Request · completed","History error: 1")):
            flow=load_flow()()
            flow.hass.config.language=language
            flow.config_entry=NS(entry_id="entry",data={"primary_label":"Test"},options={"other":"keep"})
            api=flow.async_step_runtime_diagnostics.__func__.__globals__["conversation"]
            api.async_get_agent=lambda hass,aid:NS(performance_snapshot=lambda:snapshot)
            form=await flow.async_step_runtime_diagnostics()
            self.assertEqual(form["step_id"],"runtime_diagnostics")
            self.assertEqual(form["data_schema"],{})
            report=form["description_placeholders"]["report"]
            self.assertTrue(report.startswith(prefix),report)
            self.assertIn(exception,report)
            self.assertEqual(len(report.splitlines()),3)
            self.assertEqual(await flow.async_step_runtime_diagnostics({}),{"reason":"diagnostics_finished"})
            self.assertEqual(flow.config_entry.options,{"other":"keep"})
            self.assertEqual(flow.config_entry.data,{"primary_label":"Test"})
        self.assertEqual(snapshot,before)

    async def test_rc1_basic_unchanged_does_not_create_options_or_remove_markers(self):
        flow=load_flow()()
        values={"fallback_agent":"conversation.home_assistant","primary_label":"Home",
                "secondary_label":"Second","secondary":""}
        flow.config_entry=NS(entry_id="entry",data=dict(values),
            options={"history_sgcc_primary":"1234","native_lights":True,"other":"keep"})
        before=dict(flow.config_entry.options)
        await flow.async_step_basic()
        result=await flow.async_step_basic(values)
        self.assertEqual(result,{"reason":"basic_unchanged"})
        self.assertEqual(flow.config_entry.options,before)
        self.assertEqual(flow.config_entry.data,values)

    async def test_rc1_basic_stale_entry_data_requires_reopen(self):
        flow=load_flow()()
        values={"fallback_agent":"conversation.home_assistant","primary_label":"Home",
                "secondary_label":"Second","secondary":""}
        flow.config_entry=NS(entry_id="entry",data=dict(values),options={"other":"keep"})
        await flow.async_step_basic()
        flow.config_entry.data["primary_label"]="Updated elsewhere"
        result=await flow.async_step_basic({**values,"primary_label":"Stale form"})
        self.assertEqual(result["errors"]["base"],"settings_changed")
        self.assertNotIn("data",result)
        self.assertEqual(flow.config_entry.data["primary_label"],"Updated elsewhere")
        self.assertEqual(flow.config_entry.options,{"other":"keep"})
        await flow.async_step_basic()
        result=await flow.async_step_basic({**values,"primary_label":"Updated elsewhere"})
        self.assertEqual(result,{"reason":"basic_unchanged"})
