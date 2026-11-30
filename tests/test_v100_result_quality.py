import unittest
from datetime import datetime, timezone
from decimal import Decimal
from dataclasses import FrozenInstanceError
import test_menu
from nexora_menu_test.core.targets import TargetKind,TargetRef
from nexora_menu_test.core.models import QueryRequest
from nexora_menu_test.core.quality import (Observation, Coverage, QueryResult, QueryStatus,
    DataQuality, SourceRef, Limitation, quality_tags)

T=TargetRef(TargetKind.DEVICE,"test-device")
Q=QueryRequest("appliance",T,"energy")

def obs(value, quality=DataQuality.VALID, unit=None, metric="energy", **kwargs):
    return Observation(metric,T,value,unit,quality,**kwargs)

class ResultTests(unittest.TestCase):
    def test_zero_false_empty_list_are_facts(self):
        for v in (0,False,()):
            self.assertEqual(obs(v).value,v)

    def test_decimal_and_nonfinite(self):
        self.assertEqual(obs(Decimal("83.36"),unit="CNY").value,Decimal("83.36"))
        for v in (83.36, "83.36",Decimal("NaN")):
            with self.assertRaises(ValueError):
                obs(v,unit="CNY")
        for v in (float("inf"),float("nan"),[1],{"a":1},Decimal("Infinity")):
            with self.assertRaises(ValueError):
                obs(v)

    def test_missing_not_fabricated(self):
        for q in (DataQuality.UNKNOWN,DataQuality.UNAVAILABLE,DataQuality.INVALID,DataQuality.CAPABILITY_LIMITED):
            self.assertIsNone(obs(None,q).value)
            with self.assertRaises(ValueError):
                obs(0,q)
        with self.assertRaises(ValueError):
            obs(None)

    def test_source_and_timestamps(self):
        stamp=datetime(2026,11,28,tzinfo=timezone.utc)
        o=obs(1,source=SourceRef("entity","opaque-id"),observed_at=stamp,read_at=stamp)
        self.assertEqual(o.observed_at,stamp)
        with self.assertRaises(ValueError):
            obs(1,observed_at=stamp.replace(tzinfo=None))

    def test_mixed_limit_keeps_independent_gap(self):
        r=QueryResult(Q,QueryStatus.COMPLETED,(
            obs(None,DataQuality.STATE_LIMITED),
            obs(107,metric="total_energy"),
            obs(None,DataQuality.UNAVAILABLE,metric="total_water")))
        self.assertEqual(quality_tags(r),{"state_limited","valid","unavailable","partial_state_limit"})

    def test_per_metric_coverage(self):
        c=(Coverage("temp",T,3,3),Coverage("hum",T,2,3,("area-3",)))
        r=QueryResult(Q,QueryStatus.COMPLETED,(obs(1),),c)
        self.assertEqual(quality_tags(r),{"valid","partial"})
        with self.assertRaises(ValueError):
            Coverage("temp",T,4,3)
        with self.assertRaises(ValueError):
            Coverage("temp",T,3,3,("missing",))

    def test_unknown_coverage_not_zero(self):
        c=Coverage("energy",T,0)
        self.assertIsNone(c.expected)

    def test_completed_is_not_empty(self):
        with self.assertRaises(ValueError):
            QueryResult(Q,QueryStatus.COMPLETED)
        with self.assertRaises(ValueError):
            QueryResult(Q,QueryStatus.TIMEOUT)
        r=QueryResult(Q,QueryStatus.TIMEOUT,(obs(1),),limitations=(Limitation("deadline"),))
        self.assertEqual(r.observations[0].value,1)
        self.assertEqual(r.status,QueryStatus.TIMEOUT)

    def test_legacy_is_explicitly_unstructured(self):
        r=QueryResult(Q,QueryStatus.COMPLETED,legacy_text="legacy output")
        self.assertEqual(quality_tags(r),{"unstructured"})
        with self.assertRaises(ValueError):
            QueryResult(Q,QueryStatus.COMPLETED,(obs(1),),legacy_text="legacy output")

    def test_result_immutable(self):
        r=QueryResult(Q,QueryStatus.COMPLETED,(obs(1),))
        with self.assertRaises(FrozenInstanceError):
            r.status=QueryStatus.ERROR
        with self.assertRaises(ValueError):
            QueryResult(Q,QueryStatus.COMPLETED,[obs(1)])
