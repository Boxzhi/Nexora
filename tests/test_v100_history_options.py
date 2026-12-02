import unittest
from types import SimpleNamespace as NS
from test_v100_utility_options import load_flow
from nexora_menu_test.providers.utilities.history_audit import AuditReport
from nexora_menu_test.core.bindings import BindingSnapshot

class HistoryOptionsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.flow=load_flow()()
        self.flow.config_entry=NS(data={"independent_native_default":True},options={"other":"keep"})
        from unittest.mock import AsyncMock
        self.flow._binding_view=NS(preview=NS(proposals=()),snapshot=BindingSnapshot(0,()))
        self.flow._binding_editor=lambda:NS(async_open=AsyncMock(return_value=self.flow._binding_view))
        async def preview(config):
            self.config=config
            return (AuditReport("h.j","cache_unavailable","missing"),)
        self.flow._history_preview=preview

    async def test_configuration_preview_and_confirmation(self):
        f=await self.flow.async_step_init({"action":"history"})
        self.assertEqual(f["step_id"],"history_config")
        f=await self.flow.async_step_history_config({"history_sgcc_primary":"1234","history_sgcc_secondary":"","history_crcgas":False})
        self.assertEqual(f["step_id"],"history_confirm")
        self.assertIn("cache_unavailable",f["description_placeholders"]["report"])
        self.assertNotIn("1234",f["description_placeholders"]["report"])
        bad=await self.flow.async_step_history_confirm({"confirm":False})
        self.assertEqual(bad["errors"]["base"],"binding_confirm_required")
        result=await self.flow.async_step_history_confirm({"confirm":True})
        self.assertEqual(result["data"],{"other":"keep","history_sgcc_primary":"1234","history_sgcc_secondary":"","history_crcgas":False})
        self.assertEqual(self.flow.config_entry.options,{"other":"keep"})

    async def test_invalid_overlap_and_stale_options(self):
        await self.flow.async_step_init({"action":"history"})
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
        await self.flow.async_step_init({"action":"history"})
        f=await self.flow.async_step_history_config({"history_sgcc_primary":"1234"})
        self.assertIn("preview_failed",f["description_placeholders"]["report"])
        self.assertNotIn("data",f)

    async def test_alpha9_native_history_source_summary_not_cache_parity(self):
        from nexora_menu_test.providers.utilities.history_audit import inspect_direct
        from test_v100_history_audit import direct,D,M
        self.flow.config_entry=NS(data={"independent_native_default":True},options={"history_sgcc_primary":"1234","other":"keep"})
        async def preview(config):
            return (inspect_direct("h.j",direct(D,M),"unavailable"),)
        self.flow._history_preview=preview
        self.flow._history_base=dict(self.flow.config_entry.options)
        f=await self.flow.async_step_history_config({"history_sgcc_primary":"1234"})
        report=f["description_placeholders"]["report"]
        self.assertIn("source_ready",report)
        self.assertIn("daily: source=2, duplicates=0, invalid=0",report)
        self.assertNotIn("old-only",report)
        self.assertNotIn("new-only",report)
