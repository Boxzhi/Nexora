import unittest
from datetime import datetime,timezone
import test_menu
from nexora_menu_test.providers.appliances.bath_heater import evaluate
from nexora_menu_test.providers.appliances.contract import METRICS
from nexora_menu_test.providers.appliances.result import Report
from nexora_menu_test.providers.appliances.readings import Readings,RoleSnapshot
from nexora_menu_test.core.targets import TargetKind,TargetRef
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.core.quality import DataQuality
from nexora_menu_test.data_access.entity_reader import EntitySnapshot

NOW=datetime(2026,11,30,tzinfo=timezone.utc)
DEFAULT=dict(main="auto",light="on",heat="on",blow="on",vent="off",
    heatlevel="高",ventlevel="低",blowlevel="中",fault="No Faults",
    sterilize="杀菌进行中",steriletime="3",lighttimer="on",lightremain="5",
    heattimer="on",heatremain="6",temp="23.5",target="35")

def run(q,attrs=None,**changes):
    roles={}
    for k,v in {**DEFAULT,**changes}.items():
        ref=EntityRef("sensor.test_"+k)
        roles[k]=RoleSnapshot(ref,EntitySnapshot(ref,v,
          ({"current_temperature":20,"preset_mode":"干燥"} if attrs is None else attrs) if k=="main" else {}))
    return evaluate("测试浴霸",q,Report(Readings(roles),TargetRef(TargetKind.DEVICE,"bath"),q,NOW))

class BathTests(unittest.TestCase):
    def test_all_16_metrics(self):
        expected={"status":"：照明已开启，暖风已开启，换气已关闭，吹风已开启。",
                  "heat":"暖风：已开启。","vent":"换气：已关闭。","blow":"吹风：已开启。","light":"照明：已开启。",
                  "heatlevel":"暖风档位：高。","ventlevel":"换气档位：未运行。","blowlevel":"吹风档位：中。",
                  "temp":"设备报告温度：23.5℃。","target":"取暖设定温度：35.0℃。",
                  "mode":"设备报告模式：干燥。","fault":"故障：设备未报告故障。",
                  "sterilize":"杀菌状态：杀菌进行中。","steriletime":"杀菌剩余时间：3.0分钟。",
                  "lightremain":"照明延时关闭：5.0分钟后关闭（设备报告）。",
                  "heatremain":"浴霸延时关闭：6.0分钟后关闭（设备报告）。"}
        self.assertEqual(set(expected),METRICS["b"])
        for q,text in expected.items():
            self.assertEqual(run(q).speech,"测试浴霸"+text)
    def test_independent_function_state(self):
        self.assertEqual(run("heatlevel",heat="off").limitations[0].code,"heat_off")
        self.assertIn("不可用",run("blowlevel",blow="unavailable").speech)
        self.assertIn("数据不可用",run("ventlevel",vent="on",ventlevel="unknown").speech)
        self.assertIn("暖风未开启",run("target",heat="off").speech)
        self.assertIn("数据不可用",run("target",target="46").speech)
        self.assertIn("照明已关闭，暖风已开启，换气数据不可用",run("status",light="off",vent="unavailable").speech)
    def test_temperature_fallback_exact_caveat(self):
        self.assertIn("20.0℃（非独立实时室温）",run("temp",temp="unknown",main="off").speech)
        self.assertIn("20.0℃。",run("temp",temp="100").speech)
        self.assertNotIn("非独立",run("temp",temp="100").speech)
        self.assertIn("数据不可用（非独立实时室温）",run("temp",temp="unknown",main="unavailable").speech)
        self.assertIn("-30.0℃",run("temp",temp="-30").speech)
    def test_timer_and_sterilize(self):
        self.assertIn("当前未在杀菌",run("steriletime",sterilize="Idle").speech)
        self.assertIn("数据不可用",run("steriletime",sterilize="unknown").speech)
        self.assertIn("未启用",run("lightremain",lighttimer="off").speech)
        self.assertIn("数据不可用",run("heatremain",heatremain="-1").speech)
        self.assertIn("0.0分钟",run("heatremain",heatremain="0").speech)
    def test_mode_fault_and_missing_not_normal(self):
        self.assertIn("数据不可用",run("mode",attrs={"preset_mode":"未知模式"}).speech)
        self.assertIn("状态未知",run("fault",fault="unknown").speech)
        self.assertIn("故障：传感器故障",run("fault",fault="传感器故障").speech)
