import unittest
from datetime import datetime,timezone,date
from dataclasses import replace
import test_menu
from nexora_menu_test.core.targets import TargetKind,TargetRef
from nexora_menu_test.core.bindings import EntityRef,BindingSnapshot
from nexora_menu_test.core.periods import PeriodSpec,PeriodKind
from nexora_menu_test.core.quality import Observation,DataQuality,Coverage,QueryStatus,Limitation
from nexora_menu_test.core.execution import ExecutionContext,QuerySuperseded
from nexora_menu_test.data_access.entity_reader import EntitySnapshot,freeze
from nexora_menu_test.data_access.history import HistoryRequest,HistoryBatch

T=TargetRef(TargetKind.ACCOUNT,"test-account")
E=EntityRef("sensor.test_value")
NOW=datetime(2026,11,30,tzinfo=timezone.utc)

class AccessTests(unittest.TestCase):
    def test_nested_state_snapshot_is_immutable_copy(self):
        attrs={"history":[{"value":0}],"enabled":False}
        s=EntitySnapshot(E,"0",attrs,last_updated=NOW)
        attrs["history"][0]["value"]=42
        self.assertEqual(s.attributes["history"][0]["value"],0)
        self.assertIs(s.value("enabled"),False)
        with self.assertRaises(TypeError):
            s.attributes["history"][0]["value"]=3

    def test_unknown_states_are_not_zero(self):
        for state in ("unknown","unavailable",""):
            self.assertFalse(EntitySnapshot(E,state,{}).available)
        self.assertTrue(EntitySnapshot(E,"0",{}).available)
        self.assertIsNone(EntitySnapshot(E,"0",{}).value("missing"))

    def test_invalid_snapshot_and_nested_attributes(self):
        with self.assertRaises(ValueError):
            EntitySnapshot(E,"1",{},last_updated=NOW.replace(tzinfo=None))
        with self.assertRaises(ValueError):
            freeze({1:"invalid key"})
        with self.assertRaises(ValueError):
            freeze(object())
        item=0
        for i in range(18):
            item=[item]
        with self.assertRaises(ValueError):
            freeze(item)

    def test_history_scope_and_dates(self):
        q=HistoryRequest("test-source",T,"usage",PeriodSpec.month(2026,11))
        o=Observation("usage",T,0,"kWh",DataQuality.VALID,period=PeriodSpec.day(date(2026,11,1)))
        b=HistoryBatch(q,QueryStatus.COMPLETED,(o,),refreshed_at=NOW)
        self.assertEqual(b.records[0].value,0)
        for wrong in (replace(o,period=PeriodSpec.day(date(2026,12,1))),
                      replace(o,target=TargetRef(TargetKind.ACCOUNT,"other")),
                      replace(o,metric="cost"),replace(o,period=None)):
            with self.assertRaises(ValueError):
                HistoryBatch(q,QueryStatus.COMPLETED,(wrong,))

    def test_empty_history_requires_evidence(self):
        q=HistoryRequest("test-source",T,"usage",PeriodSpec.month(2026,11))
        with self.assertRaises(ValueError):
            HistoryBatch(q,QueryStatus.COMPLETED)
        b=HistoryBatch(q,QueryStatus.COMPLETED,coverage=(Coverage("usage",T,0,30),))
        self.assertEqual(b.coverage[0].valid,0)
        with self.assertRaises(ValueError):
            HistoryBatch(q,QueryStatus.TIMEOUT)
        self.assertEqual(HistoryBatch(q,QueryStatus.TIMEOUT,limitations=(Limitation("deadline"),)).status,QueryStatus.TIMEOUT)

    def test_reject_inappropriate_history_period(self):
        with self.assertRaises(ValueError):
            HistoryRequest("test-source",T,"usage",PeriodSpec(PeriodKind.CURRENT_STATE))

    def test_execution_checkpoint(self):
        clock=[10.0]
        active=[True]
        c=ExecutionContext(BindingSnapshot(1),None,None,NOW,12.0,2,
                           lambda:active[0],lambda:clock[0])
        c.checkpoint()
        self.assertEqual(c.remaining_seconds(),2.0)
        clock[0]=12.0
        with self.assertRaises(TimeoutError):
            c.checkpoint()
        active[0]=False
        with self.assertRaises(QuerySuperseded):
            c.checkpoint()


    def test_history_coverage_does_not_exceed_requested_range(self):
        q=HistoryRequest("test-source",T,"usage",PeriodSpec.month(2026,11))
        coverage=Coverage("usage",T,1,1,period=PeriodSpec.month(2026,12))
        with self.assertRaises(ValueError):
            HistoryBatch(q,QueryStatus.COMPLETED,coverage=(coverage,))
