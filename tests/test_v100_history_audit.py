import unittest
from datetime import datetime,timezone
from types import MappingProxyType,SimpleNamespace as NS
from test_v100_utility_parity import NOW,Reader,SOURCE,profile,slots_for
from nexora_menu_test.providers.utilities import history_audit as a
from nexora_menu_test.providers.utilities import history_comparison as reference_history
from nexora_menu_test.providers.utilities.history_sources import HistoryReading,SourceConfig,HistorySources
from nexora_menu_test.providers.utilities.utility_templates import extract
from nexora_menu_test.providers.utilities.provider import evaluate
from nexora_menu_test.providers.utilities.contract import registry,request_for
from nexora_menu_test.data_access.entity_reader import EntitySnapshot
from nexora_menu_test.core.bindings import EntityRef,BindingSnapshot,BindingOrigin
from nexora_menu_test.discovery.provider_profiles import project,assess,catalog
from nexora_menu_test.discovery.provider_roles import proposal
from test_v100_provider_roles import inventory

def old(daily,monthly,status="ready"):
    return EntitySnapshot(EntityRef("sensor.cache"),status,{"daily":daily,"monthly":monthly,"last_success":NOW.isoformat()})

def direct(daily,monthly,status="ready"):
    return HistoryReading("h.j",status,{"daily":daily,"monthly":monthly},NOW)

D=[{"period":"2026-11-29","usage":"0.00"},{"period":"2026-11-28","usage":2}]
M=[{"period":"2026-11","usage":"10","charge":"20.00"}]

class AuditTests(unittest.IsolatedAsyncioTestCase):
    def test_order_and_numeric_representation_do_not_change_result(self):
        r=reference_history.compare("h.j",old(D,M),direct(list(reversed(D)),[{"period":"2026-11","usage":10.0,"charge":20}]))
        self.assertTrue(r.exact)
        self.assertEqual(r.parts[0].changed_periods,0)
        self.assertNotIn("2026-11",str(r.summary()))
        self.assertNotIn("sensor.cache",str(r.summary()))

    def test_cache_only_duplicate_and_same_period_changes(self):
        r=reference_history.compare("h.j",old(D+D[:1],M),direct(D,M))
        self.assertEqual(r.status,"cache_only_records")
        self.assertEqual(r.parts[0].cache_only_rows,1)
        self.assertEqual(r.parts[0].cache_only_periods,0)
        self.assertEqual(r.parts[0].cache_duplicate_periods,1)
        r=reference_history.compare("h.j",old(D,M),direct(D[1:],M))
        self.assertEqual(r.parts[0].cache_only_periods,1)
        r=reference_history.compare("h.j",old(D,M),direct(D,[{"period":"2026-11","usage":10,"charge":21}]))
        self.assertEqual(r.status,"changed_records")
        self.assertEqual(r.parts[1].changed_periods,1)

    def test_new_rows_empty_invalid_and_source_error_never_exact(self):
        cases=[
            (old(D,M),direct(D+[{"period":"2026-11-27","usage":3}],M),"source_extended"),
            (old([],[]),direct([],[]),"empty_or_partial"),
            (old(D,M),direct([],[],"error"),"source_error"),
            (None,direct(D,M),"cache_unavailable"),
            (old(D,M,"unknown"),direct(D,M),"cache_unavailable"),
            (old(D+D[:1],M),direct(D+D[:1],M),"equal_with_duplicates"),
            (old([{"period":"bad","usage":-1}],M),direct([{"period":"bad","usage":-1}],M),"equal_with_invalid_rows"),
            (old(None,M),direct(D,M),"invalid_snapshot"),
        ]
        for cache,source,status in cases:
            with self.subTest(status=status):
                self.assertEqual(reference_history.compare("h.j",cache,source).status,status)

    def test_cache_change_while_reading_blocks_exact_result(self):
        r=reference_history.compare("h.j",old(D,M),direct(D,M),after=old(D[1:],M),check_stability=True)
        self.assertEqual(r.status,"cache_changed_during_read")

    async def test_audit_uses_only_configured_roles_and_no_cache_writes(self):
        calls=[]
        async def sgcc(suffix):
            calls.append(suffix)
            return {"daily":D,"monthly":M}
        async def gas():
            self.fail("unconfigured gas read")
        config=SourceConfig((("j","1234"),))
        sources=HistorySources(config,sgcc,gas,clock=lambda:NOW)
        class R:
            async def async_read(self,ref):
                return old(D,M)
        got=await reference_history.audit_sources(config,sources,R(),{"h.j":EntityRef("sensor.cache")})
        self.assertEqual(len(got),1)
        self.assertTrue(got[0].exact)
        self.assertEqual(calls,["1234"])

    def test_explicit_sources_enable_history_without_cache_entities(self):
        p=project(BindingSnapshot(0,()),inventory(),history_config=SourceConfig((("j","1234"),),True))
        caps=catalog()
        chosen=[c for c in caps.values() if c["intent"]=="LuxeUtilityQuery" and c["slots"]["utility_metric"].startswith("h_")]
        for c in chosen:
            slots=c["slots"]
            expected=slots["utility_kind"]=="g" or slots["utility_kind"]=="e" and slots["luxe_utility_property"]=="j"
            self.assertEqual(assess(p,c).status!="hidden",expected,c["id"])
        self.assertFalse(p.utilities.refs)
        self.assertEqual(a.config_from_options({"history_sgcc_primary":"1234","history_crcgas":True}),p.history_config)

    def test_rc_legacy_proposal_never_suggests_source_and_explicit_blank_preserved(self):
        b=proposal("utility.e.j",{"balance":(EntityRef("sensor.electricity_charge_balance_1234"),)},BindingOrigin.LEGACY)
        view=NS(preview=NS(proposals=(b,)),snapshot=BindingSnapshot(0,()))
        self.assertNotIn("history_sgcc_primary",a.source_defaults(view,{}))
        self.assertEqual(a.source_defaults(view,{"history_sgcc_primary":""})["history_sgcc_primary"],"")

    def test_beta_defaults_from_saved_reviewed_binding_without_legacy_scan(self):
        from dataclasses import replace
        from nexora_menu_test.core.bindings import BindingDisposition
        b=proposal("utility.e.j",{"balance":(EntityRef("sensor.electricity_charge_balance_1234"),)},BindingOrigin.MANUAL)
        view=NS(preview=NS(proposals=()),snapshot=BindingSnapshot(1,(b,)))
        # A proposed mapping is not a saved, active binding.
        self.assertNotIn("history_sgcc_primary",a.source_defaults(view,{}))
        b=replace(b,disposition=BindingDisposition.ACTIVE)
        view.snapshot=BindingSnapshot(2,(b,))
        self.assertEqual(a.source_defaults(view,{})["history_sgcc_primary"],"1234")
        self.assertEqual(a.source_defaults(view,{"history_sgcc_primary":""})["history_sgcc_primary"],"")
        excluded=replace(b,roles=(),disposition=BindingDisposition.EXCLUDED)
        view.snapshot=BindingSnapshot(3,(excluded,))
        self.assertNotIn("history_sgcc_primary",a.source_defaults(view,{}))

    async def test_all_history_replies_direct_vs_legacy(self):
        b=extract(SOURCE)
        contracts=registry()
        reader=Reader()
        comparisons=0
        for now in (NOW,datetime(2026,1,15,tzinfo=timezone.utc),datetime(2024,2,29,tzinfo=timezone.utc)):
            for mode in ("normal","zero","duplicate","invalid","unbilled","negative"):
                profile(reader,b,now,mode)
                async def sgcc(suffix):
                    role="h.j" if suffix=="1234" else "h.l"
                    v=reader.values[b.refs[role].entity_id][1]
                    return {k:v[k] for k in ("daily","monthly")}
                async def gas():
                    v=reader.values[b.refs["h.g"].entity_id][1]
                    return {k:v[k] for k in ("usage","charge")}
                sources=HistorySources(SourceConfig((("j","1234"),("l","5678")),True),sgcc,gas,clock=lambda:now)
                session=sources.session()
                for c in contracts.values():
                    if not c["slots"]["utility_metric"].startswith("h_"):
                        continue
                    req=request_for(c,NS(capability=c["id"],slots=slots_for(c,now)),contracts,now.date())
                    legacy=await evaluate(req,b,reader,now)
                    direct=await evaluate(req,b,reader,now,history_session=session)
                    self.assertEqual(legacy.speech,direct.speech,(c["id"],mode,now))
                    comparisons+=1
        self.assertGreater(comparisons,1000)

    async def test_alpha9_direct_audit_is_opt_in_and_never_claims_parity(self):
        config=SourceConfig((("j","1234"),))
        async def sgcc(suffix):
            return {"daily":D,"monthly":M}
        sources=HistorySources(config,sgcc,None,clock=lambda:NOW)
        class Reader:
            async def async_read(self,ref):
                return old([],[],"unavailable")
        refs={"h.j":EntityRef("sensor.cache")}
        legacy=await reference_history.audit_sources(config,sources,Reader(),refs)
        self.assertEqual(legacy[0].status,"cache_unavailable")
        report=(await reference_history.audit_sources(config,sources,Reader(),refs,allow_direct=True))[0]
        self.assertEqual(report.status,"source_ready")
        self.assertFalse(report.exact)
        self.assertEqual([p.source_rows for p in report.parts],[2,1])
        for daily,monthly,status in (([],M,"source_empty_or_partial"),
                (D+D[:1],M,"source_duplicates"),
                ([{"period":"bad","usage":1}],M,"source_invalid")):
            self.assertEqual(a.inspect_direct("h.j",direct(daily,monthly)).status,status)

    async def test_alpha9_direct_audit_cannot_hide_a_recovered_cache(self):
        config=SourceConfig((("j","1234"),))
        async def sgcc(suffix):
            return {"daily":D,"monthly":M}
        sources=HistorySources(config,sgcc,None,clock=lambda:NOW)
        class Reader:
            count=0
            async def async_read(self,ref):
                self.count+=1
                return old([],[],"unavailable") if self.count==1 else old(D,M)
        r=await reference_history.audit_sources(config,sources,Reader(),{"h.j":EntityRef("sensor.cache")},allow_direct=True)
        self.assertEqual(r[0].status,"cache_changed_during_read")

    async def test_rc_preview_reads_only_configured_current_sources(self):
        from unittest.mock import patch
        calls=[]
        async def sgcc(suffix):
            calls.append(suffix)
            return {"daily":D,"monthly":M}
        async def gas():
            self.fail("unconfigured gas read")
        config=SourceConfig((("j","1234"),))
        sources=HistorySources(config,sgcc,gas,clock=lambda:NOW)
        with patch.object(HistorySources,"from_hass",return_value=sources):
            reports=await a.async_preview(NS(),config)
        self.assertEqual(calls,["1234"])
        self.assertEqual(len(reports),1)
        self.assertEqual(reports[0].status,"source_ready")
        self.assertEqual([p.source_rows for p in reports[0].parts],[2,1])
        self.assertFalse(hasattr(reports[0],"cache_state"))
        self.assertFalse(hasattr(reports[0].parts[0],"cache_rows"))
        with self.assertRaises(ValueError):
            await a.inspect_sources(SourceConfig((),True),sources)
