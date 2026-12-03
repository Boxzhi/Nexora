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
            return (AuditReport("h.j","source_error"),)
        self.flow._history_preview=preview

    async def test_configuration_preview_and_confirmation(self):
        f=await self.flow.async_step_history()
        self.assertEqual(f["step_id"],"history_config")
        f=await self.flow.async_step_history_config({"history_sgcc_primary":"1234","history_sgcc_secondary":"","history_crcgas":False})
        self.assertEqual(f["step_id"],"history_confirm")
        self.assertIn("数据源读取失败",f["description_placeholders"]["report"])
        self.assertNotIn("旧缓存",f["description_placeholders"]["report"])
        self.assertNotIn("1234",f["description_placeholders"]["report"])
        bad=await self.flow.async_step_history_confirm({"confirm":False})
        self.assertEqual(bad["errors"]["base"],"binding_confirm_required")
        result=await self.flow.async_step_history_confirm({"confirm":True})
        self.assertEqual(result["data"],{"other":"keep","history_sgcc_primary":"1234","history_sgcc_secondary":"","history_crcgas":False})
        self.assertEqual(self.flow.config_entry.options,{"other":"keep"})

    async def test_invalid_overlap_and_stale_options(self):
        await self.flow.async_step_history()
        bad=await self.flow.async_step_history_config({"history_sgcc_primary":"1234","history_sgcc_secondary":"001234"})
        self.assertEqual(bad["errors"]["base"],"history_invalid")
        await self.flow.async_step_history_config({"history_sgcc_primary":"1234"})
        self.flow.config_entry.options["other"]="changed"
        bad=await self.flow.async_step_history_confirm({"confirm":True})
        self.assertEqual(bad["errors"]["base"],"settings_changed")

    async def test_preview_failure_is_explicit_not_cutover(self):
        async def failed(config):
            raise TimeoutError()
        self.flow._history_preview=failed
        await self.flow.async_step_history()
        f=await self.flow.async_step_history_config({"history_sgcc_primary":"1234"})
        self.assertIn("核验失败",f["description_placeholders"]["report"])
        self.assertNotIn("data",f)

    async def test_alpha9_native_history_source_summary_not_cache_parity(self):
        from nexora_menu_test.providers.utilities.history_audit import inspect_direct
        from test_v100_history_audit import direct,D,M
        self.flow.config_entry=NS(data={"independent_native_default":True},options={"history_sgcc_primary":"1234","other":"keep"})
        async def preview(config):
            return (inspect_direct("h.j",direct(D,M)),)
        self.flow._history_preview=preview
        await self.flow.async_step_history()
        f=await self.flow.async_step_history_config({"history_sgcc_primary":"1234"})
        report=f["description_placeholders"]["report"]
        self.assertIn("数据源可用",report)
        self.assertIn("每日用电：2 条；重复账期 0；无效记录 0",report)
        self.assertNotIn("old-only",report)
        self.assertNotIn("new-only",report)

    async def test_beta_unchanged_source_verification_never_creates_options(self):
        self.flow.config_entry.options={"history_sgcc_primary":"1234","history_crcgas":False,"other":"keep"}
        f=await self.flow.async_step_history()
        f=await self.flow.async_step_history_config({"history_sgcc_primary":"1234","history_crcgas":False})
        self.assertEqual(f["step_id"],"history_result")
        self.assertEqual(f["data_schema"],{})
        self.assertNotIn("data",f)
        self.assertEqual(await self.flow.async_step_history_result({}),{"reason":"history_unchanged"})
        self.assertEqual(self.flow.config_entry.options,{"history_sgcc_primary":"1234","history_crcgas":False,"other":"keep"})

    async def test_beta_candidate_discovery_does_not_assign_and_labels_accounts(self):
        self.flow.config_entry.data.update(primary_label="Home A",secondary_label="Home B")
        async def candidates():
            return ("1234","5678")
        self.flow._history_candidates=candidates
        f=await self.flow.async_step_history()
        self.assertEqual(f["description_placeholders"]["candidates"],"1234 · 5678")
        self.assertEqual(f["description_placeholders"]["primary"],"Home A")
        self.assertEqual(f["description_placeholders"]["secondary"],"Home B")
        self.assertIn(("history_sgcc_primary",""),f["data_schema"])
        self.assertIn(("history_sgcc_secondary",""),f["data_schema"])
        self.assertEqual(self.flow.config_entry.options,{"other":"keep"})
        f=await self.flow.async_step_history_config({"history_sgcc_primary":"9999"})
        self.assertEqual(f["step_id"],"history_confirm")
        self.assertIn("Home A",f["description_placeholders"]["report"])

    async def test_beta_english_report_keeps_direct_and_parity_distinct(self):
        from nexora_menu_test.history_labels import format_reports
        from nexora_menu_test.providers.utilities.history_audit import inspect_direct
        from test_v100_history_audit import direct,D,M
        r=inspect_direct("h.j",direct(D,M))
        report=format_reports((r,),{"primary_label":"House A"},False)
        self.assertIn("House A · Source ready",report)
        self.assertIn("not proof of complete historical coverage",report)
        self.assertNotIn("cache",report)
        self.assertNotIn("old-only",report)
        self.assertNotIn("h.j",report)
        self.assertNotIn("source_ready",report)

    async def test_rc1_history_confirmation_keeps_review_labels_and_rejects_stale_data(self):
        self.flow.config_entry.data.update(primary_label="House A",secondary_label="House B")
        self.flow.config_entry.options={"history_sgcc_primary":"1234","other":"keep"}
        await self.flow.async_step_history()
        form=await self.flow.async_step_history_config({"history_sgcc_primary":"5678"})
        self.assertEqual(form["step_id"],"history_confirm")
        self.assertIn("House A",form["description_placeholders"]["report"])
        self.flow.config_entry.data["primary_label"]="Changed elsewhere"
        result=await self.flow.async_step_history_confirm({"confirm":True})
        self.assertEqual(result["errors"]["base"],"settings_changed")
        self.assertIn("House A",result["description_placeholders"]["report"])
        self.assertNotIn("Changed elsewhere",result["description_placeholders"]["report"])
        self.assertNotIn("data",result)
        self.assertEqual(self.flow.config_entry.options,{"history_sgcc_primary":"1234","other":"keep"})
        self.assertEqual(self.flow.config_entry.data["primary_label"],"Changed elsewhere")
        await self.flow.async_step_history()
        form=await self.flow.async_step_history_config({"history_sgcc_primary":"5678"})
        self.assertIn("Changed elsewhere",form["description_placeholders"]["report"])
        saved=await self.flow.async_step_history_confirm({"confirm":True})
        self.assertEqual(saved["data"],{"history_sgcc_primary":"5678","history_sgcc_secondary":"",
                                       "history_crcgas":False,"other":"keep"})
