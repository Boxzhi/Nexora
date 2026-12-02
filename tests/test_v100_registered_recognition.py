"""Source parity and registered boundary tests for stage 8.3."""
import unittest
from collections import Counter
from datetime import date
from itertools import product
import test_menu
from nexora_menu_test import registered_recognition as r
from nexora_menu_test.recognition import Candidate,Slot,compile_template

TODAY=date(2026,12,1)

class RegisteredRecognitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rr=r.RegisteredRecognizer(account_aliases=(("测试主账户","j"),("测试第二账户","l"),("测试别名","l")),
                                      fixture_aliases=(("测试灯具","lights.fixtures.living_ceiling"),))

    def test_source_integrity_and_privacy(self):
        rules=r.load_rules()
        self.assertEqual(len(rules),1696)
        self.assertEqual(Counter(x.intent for x in rules),r.COUNTS)
        for rule in rules:
            text=repr(rule)
            self.assertNotRegex(text,r"(?:light|sensor|device_tracker)\.[a-z0-9_]+|京华府|灵山何家")
        self.assertEqual(len(r.FIXTURE_ALIASES),15)
        self.assertEqual(sum(map(len,r.FIXTURE_ALIASES.values())),44)

    def test_every_original_template_has_expected_recognition(self):
        lists=r.lists_for()
        for rule in r.load_rules():
            variants,_=compile_template(rule.template)
            tokens=variants[-1]
            slots=dict(rule.slots)
            phrase=""
            for token in tokens:
                if isinstance(token,Slot):
                    word,value=lists[token.key][0]
                    slots[token.key]=value
                    phrase+=word
                else:
                    phrase+=token
            with self.subTest(template=rule.template):
                self.assertIn(Candidate(rule.intent,tuple(sorted(slots.items()))),
                              self.rr.index.recognize(phrase).candidates)

    def test_full_registered_signature_coverage_and_exclusions(self):
        lists=r.lists_for()
        # Cover every distinct fixed/semantic slot combination, one valid
        # representative per date parameter. Do not enumerate Cartesian dates.
        params={"luxe_utility_year":2025,"luxe_utility_month":2,"luxe_utility_day":1}
        covered=set()
        excluded=set()
        signatures=set()
        for rule in r.load_rules():
            _,used=compile_template(rule.template)
            keys=sorted(used)
            choices=[(params[k],) if k in params else tuple(sorted({v for _,v in lists[k]})) for k in keys]
            for vals in product(*choices):
                slots=tuple(sorted((*rule.slots,*zip(keys,vals))))
                cand=Candidate(rule.intent,slots)
                if cand in signatures:
                    continue
                signatures.add(cand)
                got=self.rr.catalog.resolve(cand,TODAY)
                if got.status=="matched":
                    covered.add(got.capability)
                elif got.status=="unregistered":
                    excluded.add(cand)
                else:
                    self.fail((cand,got))
        self.assertEqual(covered,self.rr.catalog.ids)
        self.assertEqual(len(covered),443)
        self.assertEqual(len(excluded),70)
        self.assertTrue(all(c.intent=="LuxeUtilityQuery" for c in excluded))

    def test_low_battery_and_local_aliases(self):
        for text in ("哪些设备电量低",*r.EXTRA_BATTERY):
            got=self.rr.recognize(text,TODAY)
            self.assertEqual((got.status,got.capability),("matched","home.battery.battery_low_all"),text)
        self.assertEqual(self.rr.recognize("测试灯具亮度多少",TODAY).capability,"lights.fixtures.living_ceiling.brightness")
        self.assertEqual(self.rr.recognize("测试主账户的电费余额",TODAY).capability,"utility.electric.j.basic.balance")
        self.assertEqual(self.rr.recognize("测试别名的电费余额",TODAY).capability,"utility.electric.l.basic.balance")
        with self.assertRaises(ValueError):
            r.RegisteredRecognizer(fixture_aliases=(("测试灯","light.private_entity"),))

    def test_unregistered_and_invalid_dates(self):
        out=self.rr.recognize("测试第二账户的水电气余额",TODAY)
        self.assertEqual(out.status,"unregistered")
        for text in ("2026年2月30日用了多少度电","2027年1月1日用了多少度电"):
            self.assertEqual(self.rr.recognize(text,TODAY).status,"invalid_date",text)
        out=self.rr.recognize("2026年10月电费是多少",TODAY)
        self.assertEqual(out.capability,"utility.electric.j.history.h_month_cost.h_month_cost_explicit")
        self.assertEqual(dict(out.params),{"year":2026,"month":10})
        out=self.rr.catalog.resolve(Candidate("LuxeUtilityQuery",(("utility_kind","e"),("utility_metric","balance"),("luxe_utility_property","j"),("unknown","slot"))),TODAY)
        self.assertEqual(out.status,"unregistered")

    def test_ambiguity_and_query_control_fragments(self):
        rr=r.RegisteredRecognizer(fixture_aliases=(("同名灯","lights.fixtures.living_ceiling"),("同名灯","lights.fixtures.living_spot")),
                                  account_aliases=(("同名账户","j"),("同名账户","l")))
        self.assertEqual(rr.recognize("同名灯亮度多少",TODAY).status,"ambiguous")
        self.assertEqual(rr.recognize("同名账户的电费余额",TODAY).status,"ambiguous")
        for text in ("打开客厅灯","哪些设备电量低然后关灯","不要查询低电量设备","全屋概况并打开门锁"):
            self.assertNotEqual(rr.recognize(text,TODAY).status,"matched")

    def test_alpha7_terse_bill_dynamic_accounts_and_dates(self):
        cases=[
            ("测试主账户2026年11月电费","utility.electric.j.history.h_month_cost.h_month_cost_explicit",{"year":2026,"month":11}),
            ("测试别名的2026年11月电费","utility.electric.l.history.h_month_cost.h_month_cost_explicit",{"year":2026,"month":11}),
            ("2026年1月燃气费","utility.gas.history.h_month_cost.h_month_cost_explicit",{"year":2026,"month":1}),
            ("测试第二账户2025年电费","utility.electric.l.history.h_year_cost.h_year_cost_explicit",{"year":2025}),
        ]
        for q,cid,params in cases:
            with self.subTest(q=q):
                got=self.rr.recognize(q,TODAY)
                self.assertEqual((got.status,got.capability,dict(got.params)),("matched",cid,params))
        self.assertEqual(self.rr.recognize("测试主账户2027年1月电费",TODAY).status,"invalid_date")
        self.assertEqual(self.rr.recognize("2026年1月电费政策",TODAY).status,"unmatched")

    def test_alpha8_registered_invalid_and_future_dates_have_distinct_reasons(self):
        for q,reason in (("测试主账户2027年1月电费","future"),
                         ("2026年2月30日用了多少度电","invalid"),
                         ("2027年1月1日用了多少度电","future")):
            with self.subTest(q=q):
                result=self.rr.recognize(q,TODAY)
                self.assertEqual(result.status,"invalid_date")
                self.assertEqual(result.date_error,reason)
                self.assertIsNone(result.capability)

    def test_beta2_utility_noun_aliases_preserve_registered_meaning(self):
        # Verify every new phrase with both default and dynamic account slots.
        from nexora_menu_test.semantic_lexicon import UTILITY_NOUNS,utility_noun_phrases
        expected={}
        for kind,metric,period in UTILITY_NOUNS:
            slots={"utility_kind":kind,"utility_metric":metric}
            if period:
                slots["utility_period"]=period
            for phrase in utility_noun_phrases(kind,metric,period):
                for prefix,account in (("","j"),("测试主账户","j"),("测试别名的","l")):
                    candidate=Candidate("LuxeUtilityQuery",tuple(sorted({**slots,"luxe_utility_property":account}.items())))
                    want=self.rr.catalog.resolve(candidate,TODAY)
                    got=self.rr.recognize(prefix+phrase,TODAY)
                    with self.subTest(query=prefix+phrase):
                        self.assertEqual(got,want)
                        self.assertIn(got.status,("matched","unregistered"))
                        if account=="j" or kind=="e":
                            self.assertEqual(got.status,"matched")
                        else:
                            self.assertEqual(got.status,"unregistered")
                    expected[prefix+phrase]=got.status
        self.assertEqual(len(UTILITY_NOUNS),18)
        self.assertEqual(sum(map(len,UTILITY_NOUNS.values())),50)
        self.assertEqual(len(expected),450)

    def test_beta2_annual_bill_payment_and_account_boundaries(self):
        cases={
          "测试主账户年度用电量":"utility.electric.j.basic.year_usage",
          "测试主账户年度电费":"utility.electric.j.basic.year_cost",
          "测试别名年度用电量":"utility.electric.l.basic.year_usage",
          "测试别名年度电费":"utility.electric.l.basic.year_cost",
          "测试别名年度账单累计电费":"utility.electric.l.history.h_year_cost.h_year_cost_year",
          "年度水费":"utility.water.history.h_year_cost.h_year_cost_year",
          "年度用水量":"utility.water.history.h_year_usage.h_year_usage_year",
          "年度用气量":"utility.gas.basic.year_usage",
          "年度燃气费":"utility.gas.history.h_year_cost.h_year_cost_year",
          "燃气年度缴费金额":"utility.gas.pay.year_pay",
          "燃气年度缴费次数":"utility.gas.pay.year_pay_count",
          "燃气上次缴费金额":"utility.gas.pay.last_pay",
        }
        for q,cid in cases.items():
            self.assertEqual(self.rr.recognize(q,TODAY).capability,cid,q)
        for q in ("年度电费政策","年度水费计算方法","年度燃气缴费教程",
                  "不要查询测试别名年度电费","打开灯然后查询年度电费"):
            self.assertNotEqual(self.rr.recognize(q,TODAY).status,"matched",q)
        rr=r.RegisteredRecognizer(account_aliases=(("同名账户","j"),("同名账户","l")))
        self.assertEqual(rr.recognize("同名账户年度电费",TODAY).status,"ambiguous")
