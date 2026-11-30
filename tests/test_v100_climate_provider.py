import unittest
from datetime import datetime,timezone
import test_menu
from nexora_menu_test.providers.appliances.climate import evaluate,aggregate
from nexora_menu_test.providers.appliances.contract import METRICS
from nexora_menu_test.providers.appliances.readings import Readings,RoleSnapshot
from nexora_menu_test.providers.appliances.result import Report
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.core.targets import TargetRef,TargetKind
from nexora_menu_test.core.quality import DataQuality
from nexora_menu_test.data_access.entity_reader import EntitySnapshot

NOW=datetime(2026,11,30,tzinfo=timezone.utc)
ATTR=dict(temperature=23.5,current_temperature=19.3,fan_mode="silent",
          hvac_action="heating",swing_mode="vertical",preset_mode="eco")

def report(q,device="m",state="heat",attrs=None):
    ref=EntityRef("climate.test_"+device)
    snap=EntitySnapshot(ref,state,ATTR if attrs is None else attrs,last_updated=NOW)
    return Report(Readings({"main":RoleSnapshot(ref,snap)}),TargetRef(TargetKind.DEVICE,device),q,NOW)

def run(q,state="heat",attrs=None,name="主卧空调"):
    return evaluate(name,q,report(q,state=state,attrs=attrs))

def all_query(q,m="heat",s="off"):
    return aggregate(q,(("主卧空调",report(q,"m",m)),("次卧空调",report(q,"s",s))),
                     Report(Readings({}),TargetRef(TargetKind.DEVICE_GROUP,"ac"),q,NOW))

class ClimateTests(unittest.TestCase):
    def test_all_eight_single_metrics(self):
        expected={"status":"已开启，制热模式，设定温度23.5℃，风速静音。",
                  "mode":"运行模式：制热。","action":"实际运行状态：正在制热。",
                  "target":"设定温度：23.5℃。","temp":"设备报告室温：19.3℃。",
                  "fan":"风速：静音。","swing":"扫风：上下。","preset":"预设模式：节能。"}
        self.assertEqual(set(expected),METRICS["m"])
        self.assertEqual(METRICS["m"],METRICS["s"])
        for q,speech in expected.items():
            self.assertEqual(run(q).speech,"主卧空调"+speech)
            self.assertEqual(run(q,name="次卧空调").speech,"次卧空调"+speech)
    def test_off_temperature_exception(self):
        r=run("temp","off")
        self.assertEqual(r.speech,"主卧空调设备报告室温：19.3℃（空调已关闭，读数可能未实时刷新）。")
        self.assertEqual(r.limitations[0].code,"off_temperature_may_be_stale")
        for q in METRICS["m"]-{"temp","status"}:
            self.assertEqual(run(q,"off").speech,"主卧空调已关闭，无当前运行参数。")
    def test_unknown_unavailable_and_bounds(self):
        for state in ("unknown","unavailable","heat_cool","bad"):
            for q in METRICS["m"]:
                self.assertIn("不可用" if state=="unavailable" else "未知",run(q,state).speech)
        for t in (15.5,30.5,True,"nan"):
            self.assertIn("数据不可用",run("target",attrs={"temperature":t}).speech)
        self.assertIn("-50.0℃",run("temp",attrs={"current_temperature":-50}).speech)
    def test_aggregate_all_four_queries(self):
        self.assertEqual(all_query("count").speech,"家里已确认开启的空调有1台。")
        for q in METRICS["ac"]-{"count"}:
            self.assertEqual(all_query(q).speech,run(q).speech+run(q,"off",name="次卧空调").speech)
    def test_aggregate_partial_count(self):
        r=all_query("count","cool","unavailable")
        self.assertEqual(r.speech,"家里已确认开启的空调有1台，另有1台状态无法确认。")
        self.assertEqual(r.observations[0].quality,DataQuality.PARTIAL)
        self.assertEqual(r.observations[0].value,1)
        self.assertEqual(all_query("count","unknown","unavailable").speech,"家里已确认开启的空调有0台，另有2台状态无法确认。")
