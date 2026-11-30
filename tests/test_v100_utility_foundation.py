import unittest
from datetime import date,datetime,timezone
from types import SimpleNamespace
import test_menu
from nexora_menu_test.providers.utilities.contract import registry,request_for
from nexora_menu_test.providers.utilities.readings import fmt,debt,stamp

class UtilityFoundation(unittest.TestCase):
    def test_exact_catalog_and_periods(self):
        rows=registry()
        self.assertEqual(len(rows),136)
        self.assertEqual(sum(bool(c.get("parameter")) for c in rows.values()),34)
        for cap in rows.values():
            params={k:{"year":2024,"month":2,"day":29}[k] for k in cap.get("parameter_slots",{})}
            # relative month/day is resolved against the current year
            slots=cap["slots"]|{v:params[k] for k,v in cap.get("parameter_slots",{}).items()}
            req=request_for(cap,SimpleNamespace(capability=cap["id"],slots=slots),rows,date(2024,1,1))
            self.assertEqual(req.metric,cap["slots"]["utility_metric"])
            if req.period=="previous":
                self.assertEqual((req.year,req.month),(2023,12))
    def test_invalid_slot(self):
        rows=registry()
        cap=next(iter(rows.values()))
        with self.assertRaises(ValueError):
            request_for(cap,SimpleNamespace(capability=cap["id"],slots=cap["slots"]|{"other":1}),rows,date.today())
    def test_finite_and_debt(self):
        for bad in (None,True,"unknown","nan","inf",-1):
            self.assertEqual(fmt(bad,"num","度"),"数据不可用")
        self.assertEqual(fmt(0,"money","元"),"0.00元")
        self.assertEqual(debt("-2.5",True),"欠费2.50元")
        self.assertEqual(debt("-2.5"),"当前无欠费")
        self.assertEqual(stamp("2026-01-01T00:00:00+00:00",datetime.now(timezone.utc)),"2026-01-01 00:00:00")
