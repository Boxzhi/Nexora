"""Stage 2.1: pure contracts; no real HA runtime required."""
import unittest
from dataclasses import FrozenInstanceError
from datetime import date, datetime, timezone
import test_menu  # Install the existing isolated Nexora package namespace.
from nexora_menu_test.core.targets import TargetKind, TargetRef
from nexora_menu_test.core.periods import PeriodKind, PeriodSpec, local_today


class TargetTests(unittest.TestCase):
    def test_all_target_kinds_are_distinct(self):
        self.assertEqual(len({TargetRef(kind, "same-id") for kind in TargetKind}), 8)

    def test_stable_opaque_id(self):
        target = TargetRef(TargetKind.DEVICE, "device-42")
        self.assertEqual(target, TargetRef(TargetKind.DEVICE, "device-42"))
        with self.assertRaises(FrozenInstanceError):
            target.id = "other"

    def test_reject_invalid_targets(self):
        for kind, value in [("device","x"), (TargetKind.DEVICE,""),
                            (TargetKind.DEVICE," x"), (TargetKind.DEVICE,"a\nb"),
                            (TargetKind.DEVICE,"x"*257), (TargetKind.DEVICE,False)]:
            with self.subTest(kind=kind,value=value), self.assertRaises(ValueError):
                TargetRef(kind,value)


class PeriodTests(unittest.TestCase):
    def test_leap_day_and_month(self):
        self.assertEqual(PeriodSpec.day(date(2024,2,29)).end,date(2024,3,1))
        self.assertEqual(PeriodSpec.month(2024,2).end,date(2024,3,1))
        self.assertEqual((PeriodSpec.month(2024,2).end-date(2024,2,1)).days,29)
        self.assertEqual((PeriodSpec.month(2025,2).end-date(2025,2,1)).days,28)

    def test_year_boundary(self):
        self.assertEqual(PeriodSpec.month(2026,12).end,date(2027,1,1))
        self.assertEqual(PeriodSpec.year(2026).end,date(2027,1,1))

    def test_explicit_ha_timezone(self):
        stamp=datetime(2026,12,31,16,0,tzinfo=timezone.utc)
        self.assertEqual(local_today(stamp,"Asia/Shanghai"),date(2027,1,1))
        self.assertEqual(local_today(stamp,"UTC"),date(2026,12,31))
        with self.assertRaises(ValueError):
            local_today(stamp.replace(tzinfo=None),"UTC")

    def test_state_bill_lifetime_are_not_interchangeable(self):
        self.assertEqual(len({PeriodSpec(k) for k in
            (PeriodKind.CURRENT_STATE,PeriodKind.LATEST_BILL,PeriodKind.LIFETIME)}),3)
        self.assertEqual(PeriodSpec(PeriodKind.BILLING_CYCLE,cycle_id="provider-cycle").cycle_id,"provider-cycle")

    def test_invalid_ranges(self):
        start,end=date(2026,1,1),date(2026,2,1)
        for args in [(PeriodKind.CALENDAR_DAY,start,end),
                     (PeriodKind.CALENDAR_MONTH,date(2026,1,2),end),
                     (PeriodKind.CALENDAR_YEAR,start,end),
                     (PeriodKind.CUSTOM_RANGE,end,start),
                     (PeriodKind.CUSTOM_RANGE,start,None),
                     (PeriodKind.CUSTOM_RANGE,datetime(2026,1,1),end),
                     (PeriodKind.LATEST_BILL,start,end),
                     (PeriodKind.BILLING_CYCLE,),("calendar_month",start,end)]:
            with self.subTest(args=args),self.assertRaises(ValueError):
                PeriodSpec(*args)

    def test_custom_range_and_cycle_are_distinct(self):
        start,end=date(2026,1,20),date(2026,2,20)
        self.assertNotEqual(PeriodSpec(PeriodKind.CUSTOM_RANGE,start,end),
                            PeriodSpec(PeriodKind.BILLING_CYCLE,start,end,"cycle-1"))
