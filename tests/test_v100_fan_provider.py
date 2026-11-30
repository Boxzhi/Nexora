import unittest
from datetime import datetime,timezone
import test_menu
from nexora_menu_test.providers.appliances.fan import evaluate
from nexora_menu_test.providers.appliances.contract import METRICS
from nexora_menu_test.providers.appliances.result import Report
from nexora_menu_test.providers.appliances.readings import Readings,RoleSnapshot
from nexora_menu_test.core.targets import TargetKind,TargetRef
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.data_access.entity_reader import EntitySnapshot

NOW=datetime(2026,11,30,tzinfo=timezone.utc)
def run(q,state="on",attrs=None,light="on",natural="森林"):
    roles={}
    for k,v in {"main":state,"light":light,"natural":natural}.items():
        ref=EntityRef("sensor.test_"+k)
        a=({"percentage":74,"preset_mode":"自然风"} if attrs is None else attrs) if k=="main" else {}
        roles[k]=RoleSnapshot(ref,EntitySnapshot(ref,v,a))
    return evaluate("测试风扇",q,Report(Readings(roles),TargetRef(TargetKind.DEVICE,"fan"),q,NOW))

class FanTests(unittest.TestCase):
    def test_all_five_metrics(self):
        expected={"status":"已开启，风速74.0%，模式自然风。","speed":"风速：74.0%。",
                  "mode":"运行模式：自然风。","natural":"自然风场景：森林。","light":"照明：已开启。"}
        self.assertEqual(set(expected),METRICS["f"])
        for q,text in expected.items():
            self.assertEqual(run(q).speech,"测试风扇"+text)
    def test_light_independent_of_motor(self):
        for state in ("off","unknown","unavailable"):
            self.assertEqual(run("light",state).speech,"测试风扇照明：已开启。")
        self.assertIn("无当前运行参数",run("speed","off").speech)
    def test_natural_scene_mode_gates(self):
        for mode in ("直吹风","循环风","睡眠"):
            self.assertIn("未处于自然风模式",run("natural",attrs={"preset_mode":mode}).speech)
        self.assertIn("数据不可用",run("natural",attrs={"preset_mode":"unknown"}).speech)
        self.assertIn("数据不可用",run("natural",natural="unavailable").speech)
    def test_speed_bounds_and_unknown(self):
        for v in (True,-1,101,"unknown",float("nan")):
            self.assertIn("数据不可用",run("speed",attrs={"percentage":v}).speech)
        for v in (0,100):
            self.assertIn(str(float(v))+"%",run("speed",attrs={"percentage":v}).speech)
