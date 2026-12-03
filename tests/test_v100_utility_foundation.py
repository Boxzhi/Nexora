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

    def test_rc1_civil_period_requests_at_calendar_boundaries(self):
        rows=registry()
        count=0
        # Check the effective supplier request, not merely capability IDs.
        # Both electric accounts must use identical calendar arithmetic.
        for account in ("j","l"):
            prefix="utility.electric."+account+".history."
            for today,period,params,expected in (
                (date(2027,1,1),"yesterday",{},(2026,12,31)),
                (date(2027,1,1),"before",{},(2026,12,30)),
                (date(2024,3,1),"yesterday",{},(2024,2,29)),
                (date(2025,3,1),"yesterday",{},(2025,2,28)),
                (date(2027,1,1),"explicit",{"year":2024,"month":2,"day":29},(2024,2,29)),
                (date(2024,3,1),"year",{"month":2,"day":29},(2024,2,29)),
            ):
                cid=prefix+"day.h_day_"+period
                cap=rows[cid]
                slots=cap["slots"]|{v:params[k] for k,v in cap.get("parameter_slots",{}).items()}
                req=request_for(cap,SimpleNamespace(capability=cid,slots=slots),rows,today)
                self.assertEqual((req.year,req.month,req.day),expected,cid)
                self.assertEqual(req.property,account,cid)
                count+=1
        for prefix,account,metric in (
            ("utility.electric.j.history.","j","h_month_cost"),
            ("utility.electric.l.history.","l","h_month_cost"),
            ("utility.water.history.","j","history_cost"),
            ("utility.gas.history.","j","h_month_cost"),
        ):
            for period,params,expected in (
                ("current",{},(2027,1,0)),
                ("previous",{},(2026,12,0)),
                ("year",{"month":1},(2027,1,0)),
                ("last_year",{"month":12},(2026,12,0)),
            ):
                cid=prefix+metric+"."+metric+"_"+period
                cap=rows[cid]
                slots=cap["slots"]|{v:params[k] for k,v in cap.get("parameter_slots",{}).items()}
                req=request_for(cap,SimpleNamespace(capability=cid,slots=slots),rows,date(2027,1,1))
                self.assertEqual((req.year,req.month,req.day),expected,cid)
                self.assertEqual(req.property,account,cid)
                count+=1
            for period,params,year in (("year",{},2027),("last_year",{},2026),("explicit",{"year":2024},2024)):
                cid=prefix+"h_year_cost.h_year_cost_"+period
                cap=rows[cid]
                slots=cap["slots"]|{v:params[k] for k,v in cap.get("parameter_slots",{}).items()}
                req=request_for(cap,SimpleNamespace(capability=cid,slots=slots),rows,date(2027,1,1))
                self.assertEqual((req.year,req.month,req.day),(year,0,0),cid)
                self.assertEqual(req.property,account,cid)
                count+=1
        self.assertEqual(count,40)
        print("RC1_CIVIL_PERIOD_REQUESTS="+str(count))
