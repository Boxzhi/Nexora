"""Independent grammar kernel; no HA runtime or user bindings."""
import unittest
from unittest.mock import patch
import test_menu
from nexora_menu_test import recognition as r

def rule(text,**slots):
    return r.Rule("LuxeHomeQuery",tuple(slots.items()),text)

class RecognitionTests(unittest.TestCase):
    def test_literal_and_full_input(self):
        idx=r.SentenceIndex([rule("哪些设备电量低",luxe_home_query="battery_low",luxe_home_target="all")],{})
        out=idx.recognize(" 哪些设备电量低？ ")
        self.assertEqual(out.status,"matched")
        self.assertEqual(dict(out.candidates[0].slots),{"luxe_home_query":"battery_low","luxe_home_target":"all"})
        for query in ("不要查哪些设备电量低","哪些设备电量低并打开灯","哪些设备电量低然后关空调","哪些设备电量低\n打开灯"):
            self.assertNotEqual(idx.recognize(query).status,"matched")

    def test_original_subset_syntax_and_typed_lists(self):
        rules=[r.Rule("LuxeLightQuery",(("light_query","single_state"),),"{luxe_light_id}[现在](亮着吗|开着吗)"),
               r.Rule("LuxeUtilityQuery",(("utility_kind","e"),),"{property}[的]{year}年{month}月电费")]
        idx=r.SentenceIndex(rules,{"luxe_light_id":[("测试灯","fixture.test")],
            "property":[("主住所","j")],"year":[("2026",2026)],"month":[("1",1),("一",1)]})
        self.assertEqual(idx.recognize("测试灯现在亮着吗").status,"matched")
        self.assertEqual(idx.recognize("测试灯开着吗").status,"matched")
        got=idx.recognize("主住所的２０２６年一月电费").candidates[0]
        self.assertEqual(dict(got.slots),{"utility_kind":"e","property":"j","year":2026,"month":1})
        self.assertEqual(idx.recognize("主住所2026年13月电费").status,"unmatched")

    def test_duplicate_equivalent_and_ambiguous(self):
        idx=r.SentenceIndex([rule("{target}电量",metric="battery"),rule("{target}电量",metric="battery")],
                           {"target":[("门锁","a"),("门锁","b"),("门锁","a")]})
        got=idx.recognize("门锁电量")
        self.assertEqual(got.status,"ambiguous")
        self.assertEqual({dict(c.slots)["target"] for c in got.candidates},{"a","b"})
        idx=r.SentenceIndex([rule("灯状态",metric="state"),rule("灯状态",metric="state")],{})
        self.assertEqual(len(idx.recognize("灯状态").candidates),1)

    def test_no_longest_prefix_guess(self):
        idx=r.SentenceIndex([rule("{a}{b}")],{"a":[("甲","one"),("甲乙","two")],"b":[("乙丙","long"),("丙","short")]})
        self.assertEqual(idx.recognize("甲乙丙").status,"ambiguous")

    def test_reject_unsupported_syntax_and_slot_conflicts(self):
        for s in ("[","[]","(a)","(a|)","[a(b|c)]","{missing}","{x}{x}","<rule>","a|b","[a]"):
            with self.subTest(s=s),self.assertRaises(ValueError):
                r.SentenceIndex([rule(s)],{"x":[("甲","a")]})
        with self.assertRaises(ValueError):
            r.SentenceIndex([rule("{x}",x="fixed")],{"x":[("甲","a")]})

    def test_empty_configured_list_and_limits(self):
        idx=r.SentenceIndex([rule("{target}电量")],{"target":[]})
        self.assertEqual(idx.recognize("门锁电量").status,"unmatched")
        self.assertEqual(idx.recognize("a"*257).status,"invalid")
        idx=r.SentenceIndex([rule("电量",x="a"),rule("电量",x="b")],{})
        with patch.object(r,"MAX_CANDIDATES",1):
            self.assertEqual(idx.recognize("电量"),r.Recognition("limited"))
        with patch.object(r,"MAX_WORK",1):
            self.assertEqual(idx.recognize("电量"),r.Recognition("limited"))
        with self.assertRaises(ValueError):
            r.compile_template("".join("[a]" for _ in range(9)))
