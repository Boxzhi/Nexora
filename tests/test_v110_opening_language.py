"""Finite dynamic grammar, ambiguity and typed follow-up."""
import unittest
from nexora_menu_test.menu import opening_language,opening_allowed,opening_control

def data(*rows):
    return {"openings":{str(i):dict(name=name,kind=kind,purpose=purpose,area_name=area)
                         for i,(name,kind,purpose,area) in enumerate(rows)}}

class OpeningLanguage(unittest.TestCase):
    def test_exact_and_area_aliases(self):
        d=data(("遮光帘","curtain",None,"儿童房"),("门磁","contact","window","儿童房"),
               ("次卧窗帘","curtain",None,"次卧"))
        for text,request in (
            ("请问儿童房窗帘状态",("opening_state","0")),
            ("儿童房窗户关了吗",("opening_state","1")),
            ("遮光帘开了多少",("opening_position","0")),
            ("全屋窗户状态",("windows","all")),
            ("哪些窗户没关",("windows_open","all")),
        ):
            self.assertEqual(opening_language(d,text).opening,request,text)
        self.assertEqual(opening_language(d,"那次卧呢",("opening_position","0")).opening,("opening_position","2"))
        self.assertIsNone(opening_language(d,"那儿童房呢",None))
        self.assertIsNone(opening_language(d,"儿童房窗户百分比"))
        self.assertIsNone(opening_language(d,"遮光帘状态并关闭"))
        self.assertIsNone(opening_language(d,"cover.foo状态"))
        self.assertFalse(opening_allowed(d,"opening_state","cover.foo"))
        self.assertTrue(opening_control(d,"关遮光帘"))

    def test_same_names_and_type_isolation(self):
        d=data(("窗帘","curtain",None,"主卧"),("窗帘","curtain",None,"次卧"),
               ("窗帘","contact","cabinet","厨房"))
        self.assertIn("多个匹配",opening_language(d,"窗帘关了吗").text)
        self.assertEqual(opening_language(d,"主卧窗帘关了吗").opening,("opening_state","0"))
        self.assertEqual(opening_language(d,"次卧呢",("opening_state","0")).opening,("opening_state","1"))
        self.assertIsNone(opening_language(d,"厨房呢",("opening_state","0")))
        self.assertIsNone(opening_language(d,"窗户状态"))
