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
    ConfigFlow.async_create_entry=OptionsFlow.async_create_entry
    ConfigFlow.async_abort=OptionsFlow.async_abort
    ConfigFlow.async_show_form=OptionsFlow.async_show_form
    ce.ConfigFlow,ce.OptionsFlow=ConfigFlow,OptionsFlow
    ha.config_entries=ce
    components=ModuleType("homeassistant.components")
    components.conversation=NS()
    ha.components=components
    path=Path(__file__).resolve().parents[1]/"custom_components/nexora/config_flow.py"
    spec=importlib.util.spec_from_file_location("nexora_menu_test.config_flow",path)
    mod=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,{"voluptuous":vol,"homeassistant":ha,"homeassistant.config_entries":ce,"homeassistant.components":components}):
        spec.loader.exec_module(mod)
    return mod.ConfigFlow if initial else mod.NexoraOptionsFlow

class NativeOptions(unittest.IsolatedAsyncioTestCase):
    async def test_legacy_entries_cannot_change_mode_or_options_on_beta(self):
        from nexora_menu_test.runtime_mode import independent_enabled
        for data,options in (({},{}),({},{"native_lights":True,"other":"keep"}),
            ({"independent_native_default":True},{"independent_native":False}),
            ({},{"independent_native":"true"})):
            flow=load_flow()()
            flow.config_entry=NS(data=data,options=options)
            before=dict(options)
            self.assertFalse(independent_enabled(flow.config_entry))
            for submitted in (None,{"manage_bindings":True},{"independent_native":True}):
                self.assertEqual(await flow.async_step_init(submitted),{"reason":"migration_required"})
            self.assertEqual(flow.config_entry.options,before)

    async def test_new_install_defaults_to_native_and_no_rollback_switch(self):
        from nexora_menu_test.runtime_mode import independent_enabled,native_options,effective_settings
        flow=load_flow()()
        flow.config_entry=NS(data={"independent_native_default":True,"primary_label":"原账户"},
                             options={"native_lights":False,"other":"keep"})
        self.assertTrue(independent_enabled(flow.config_entry))
        form=await flow.async_step_init()
        self.assertEqual(form["step_id"],"native_settings")
        self.assertEqual(form["data_schema"],{("action","bindings"):{"basic":"Basic / 基础配置","bindings":"Bindings / 设备绑定","history":"History / 历史数据源"}})
        bad=await flow.async_step_native_settings({"independent_native":False})
        self.assertEqual(bad["step_id"],"native_settings")
        self.assertNotIn("data",bad)
        self.assertEqual(native_options(flow.config_entry.options),{"other":"keep"})
        self.assertEqual(effective_settings(flow.config_entry)["primary_label"],"原账户")

    async def test_alpha9_explicit_cutover_marker_remains_valid(self):
        from nexora_menu_test.runtime_mode import independent_enabled,native_options
        flow=load_flow()()
        flow.config_entry=NS(data={},options={"independent_native":True,
            "native_lights":True,"history_sgcc_primary":"1234","other":"keep"})
        self.assertTrue(independent_enabled(flow.config_entry))
        self.assertEqual((await flow.async_step_init())["step_id"],"native_settings")
        self.assertEqual(native_options(flow.config_entry.options),
            {"independent_native":True,"history_sgcc_primary":"1234","other":"keep"})

    async def test_native_basic_and_history_have_separate_entries(self):
        flow=load_flow()()
        flow.config_entry=NS(entry_id="entry",data={"independent_native_default":True,"primary_label":"主账户"},
                             options={"native_lights":True,"history_crcgas":True,"other":"keep"})
        form=await flow.async_step_native_settings({"action":"basic"})
        self.assertEqual(form["step_id"],"basic")
        self.assertIn(("primary_label","主账户"),form["data_schema"])
        from unittest.mock import AsyncMock
        from nexora_menu_test.core.bindings import BindingSnapshot
        view=NS(preview=NS(proposals=()),snapshot=BindingSnapshot(0,()))
        editor=NS(async_open=AsyncMock(return_value=view))
        flow._binding_editor=lambda:editor
        form=await flow.async_step_native_settings({"action":"history"})
        self.assertEqual(form["step_id"],"history_config")
        self.assertEqual(flow._history_base,flow.config_entry.options)
        self.assertIn(("history_crcgas",True),form["data_schema"])

    async def test_native_basic_save_preserves_sources_and_rejects_self_or_stale_review(self):
        flow=load_flow()()
        flow.config_entry=NS(entry_id="entry",data={"independent_native_default":True,
            "primary_label":"原账户","fallback_agent":"old"},
            options={"history_sgcc_primary":"1234","other":"keep","native_lights":True})
        flow.hass=NS()
        api=flow.async_step_basic.__func__.__globals__["conversation"]
        api.async_get_agent=lambda hass,aid:object() if aid in ("new","entry") else None
        from nexora_menu_test.runtime_mode import effective_settings
        await flow.async_step_native_settings({"action":"basic"})
        values={"fallback_agent":"new","primary_label":"新账户","secondary_label":"第二账户","secondary":""}
        bad=await flow.async_step_basic({**values,"fallback_agent":"entry"})
        self.assertEqual(bad["errors"]["fallback_agent"],"invalid_agent")
        bad=await flow.async_step_basic({**values,"primary_label":""})
        self.assertEqual(bad["errors"]["base"],"invalid_label")
        flow.config_entry.options["other"]="changed"
        bad=await flow.async_step_basic(values)
        self.assertEqual(bad["errors"]["base"],"binding_save_failed")
        await flow.async_step_native_settings({"action":"basic"})
        saved=await flow.async_step_basic(values)
        self.assertEqual(saved["data"],{**values,"history_sgcc_primary":"1234","other":"changed"})
        flow.config_entry.options=saved["data"]
        self.assertEqual(effective_settings(flow.config_entry)["fallback_agent"],"new")
        self.assertEqual(effective_settings(flow.config_entry)["primary_label"],"新账户")

    async def test_beta_new_install_initial_flow_no_binding_or_history_required(self):
        flow=load_flow(initial=True)()
        flow._async_current_entries=lambda:()
        flow.hass=NS()
        api=flow.async_step_user.__func__.__globals__["conversation"]
        api.async_get_agent=lambda hass,aid:object() if aid=="conversation.home_assistant" else None
        form=await flow.async_step_user()
        self.assertEqual(form["step_id"],"user")
        form=await flow.async_step_user({"fallback_agent":"bad","primary_label":"Home"})
        self.assertEqual(form["errors"]["fallback_agent"],"invalid_agent")
        form=await flow.async_step_user({"primary_label":123})
        self.assertEqual(form["errors"]["base"],"invalid_label")
        result=await flow.async_step_user({"fallback_agent":"conversation.home_assistant","primary_label":" Home "})
        self.assertEqual(result["data"],{"fallback_agent":"conversation.home_assistant",
            "primary_label":"Home","secondary_label":"第二账户","secondary":"",
            "independent_native_default":True})
        flow._async_current_entries=lambda:(object(),)
        self.assertEqual(await flow.async_step_user(),{"reason":"already_configured"})
