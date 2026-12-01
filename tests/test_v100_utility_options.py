"""Exercise the actual option form with HA-free doubles."""
import importlib.util
import test_menu
import sys
import unittest
from itertools import product
from pathlib import Path
from types import ModuleType,SimpleNamespace as NS
from unittest.mock import patch

def load_flow():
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
    return mod.NexoraOptionsFlow

class NativeOptions(unittest.IsolatedAsyncioTestCase):
    async def test_old_options_upgrade_and_default_off(self):
        flow=load_flow()()
        flow.config_entry=NS(options={"native_lights":True,"native_appliances":True,"other":"retained"})
        form=await flow.async_step_init()
        self.assertEqual(dict((k,v) for k,v in form["data_schema"]),{"native_lights":True,"native_appliances":True,"native_utilities":False,"native_home":False,"manage_bindings":False,"independent_native":False})
        for a,b,c,d in product((False,True),repeat=4):
            data={"native_lights":a,"native_appliances":b,"native_utilities":c,"native_home":d}
            result=await flow.async_step_init(data)
            self.assertEqual(result["data"],{**data,"other":"retained"})

    async def test_alpha4_options_preserved(self):
        flow=load_flow()()
        flow.config_entry=NS(options={"native_lights":True,"native_appliances":True,"native_utilities":True})
        form=await flow.async_step_init()
        self.assertEqual(dict((k,v) for k,v in form["data_schema"]),{"native_lights":True,"native_appliances":True,"native_utilities":True,"native_home":False,"manage_bindings":False,"independent_native":False})

    async def test_new_install_defaults_to_unified_and_preserves_rollback_options(self):
        from nexora_menu_test.runtime_mode import independent_enabled
        flow=load_flow()()
        flow.config_entry=NS(data={"independent_native_default":True},options={"native_lights":False,"other":"keep"})
        self.assertTrue(independent_enabled(flow.config_entry))
        form=await flow.async_step_init()
        self.assertEqual(dict((k,v) for k,v in form["data_schema"]),{"manage_bindings":False,"independent_native":True})
        saved=await flow.async_step_init({"independent_native":True,"native_lights":True})
        self.assertEqual(saved["data"],{"native_lights":False,"other":"keep","independent_native":True})
        saved=await flow.async_step_init({"independent_native":False})
        flow.config_entry.options=saved["data"]
        self.assertFalse(independent_enabled(flow.config_entry))
        form=await flow.async_step_init()
        self.assertIn(("native_lights",False),form["data_schema"])
