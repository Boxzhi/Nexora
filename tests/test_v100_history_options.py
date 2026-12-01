import unittest
from types import SimpleNamespace as NS
from test_v100_utility_options import load_flow
from nexora_menu_test.providers.utilities.history_audit import AuditReport
from nexora_menu_test.core.bindings import BindingSnapshot

class HistoryOptionsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.flow=load_flow()()
        self.flow.config_entry=NS(options={"native_home":True,"other":"keep"})
        self.flow._binding_view=NS(preview=NS(proposals=()),snapshot=BindingSnapshot(0,()))
        async def preview(config):
            self.config=config
            return (AuditReport("h.j","cache_unavailable","missing"),)
        self.flow._history_preview=preview

    async def test_configuration_preview_and_confirmation(self):
        f=await self.flow.async_step_binding_action({"action":"history"})
        self.assertEqual(f["step_id"],"history_config")
        f=await self.flow.async_step_history_config({"history_sgcc_primary":"1234","history_sgcc_secondary":"","history_crcgas":False})
        self.assertEqual(f["step_id"],"history_confirm")
        self.assertIn("cache_unavailable",f["description_placeholders"]["report"])
        self.assertNotIn("1234",f["description_placeholders"]["report"])
        bad=await self.flow.async_step_history_confirm({"confirm":False})
        self.assertEqual(bad["errors"]["base"],"binding_confirm_required")
        result=await self.flow.async_step_history_confirm({"confirm":True})
        self.assertEqual(result["data"],{"native_home":True,"other":"keep","history_sgcc_primary":"1234","history_sgcc_secondary":"","history_crcgas":False})
        self.assertEqual(self.flow.config_entry.options,{"native_home":True,"other":"keep"})

    async def test_invalid_overlap_and_stale_options(self):
        await self.flow.async_step_binding_action({"action":"history"})
        bad=await self.flow.async_step_history_config({"history_sgcc_primary":"1234","history_sgcc_secondary":"001234"})
        self.assertEqual(bad["errors"]["base"],"history_invalid")
        await self.flow.async_step_history_config({"history_sgcc_primary":"1234"})
        self.flow.config_entry.options["other"]="changed"
        bad=await self.flow.async_step_history_confirm({"confirm":True})
        self.assertEqual(bad["errors"]["base"],"binding_save_failed")

    async def test_preview_failure_is_explicit_not_cutover(self):
        async def failed(config):
            raise TimeoutError()
        self.flow._history_preview=failed
        await self.flow.async_step_binding_action({"action":"history"})
        f=await self.flow.async_step_history_config({"history_sgcc_primary":"1234"})
        self.assertIn("preview_failed",f["description_placeholders"]["report"])
        self.assertNotIn("data",f)
