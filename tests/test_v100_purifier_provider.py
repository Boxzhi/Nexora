import unittest
from datetime import datetime,timezone
import test_menu
from nexora_menu_test.providers.appliances.purifier import evaluate
from nexora_menu_test.providers.appliances.contract import METRICS
from nexora_menu_test.providers.appliances.result import Report
from nexora_menu_test.providers.appliances.readings import Readings,RoleSnapshot
from nexora_menu_test.core.targets import TargetKind,TargetRef
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.core.quality import DataQuality
from nexora_menu_test.data_access.entity_reader import EntitySnapshot

NOW=datetime(2026,11,30,tzinfo=timezone.utc)
DEFAULT=dict(main="净水中",ppc="14.9",ro="15",ppcd="3",rod="10",fault="0",bits="0",
             tds="12",temp="22",volume="200",duration="10",holiday="off",mode="默认")

def run(q,**changes):
    roles={}
    for k,v in {**DEFAULT,**changes}.items():
        ref=EntityRef("sensor.test_"+k)
        roles[k]=RoleSnapshot(ref,EntitySnapshot(ref,v,{}))
    return evaluate("测试净水器",q,Report(Readings(roles),TargetRef(TargetKind.DEVICE,"purifier"),q,NOW))

class PurifierTests(unittest.TestCase):
    def test_all_thirteen_metrics(self):
        expected={"status":"：净水中。","filters":"PPC滤芯剩余14.9%，RO滤芯剩余15.0%。",
                  "ppc":"PPC滤芯剩余：14.9%。","ro":"RO滤芯剩余：15.0%。",
                  "days":"设备估计PPC滤芯剩余3.0天，RO滤芯剩余10.0天。",
                  "replace":"：PPC滤芯寿命低于15%，建议更换；RO滤芯当前未达更换提醒阈值。",
                  "fault":"故障：设备未报告故障。",
                  "tds":"设备报告出水TDS：12.0（TDS不能单独判断饮水安全）。",
                  "temp":"设备报告水温：22.0℃。",
                  "volume":"最近上报制水量：200.0毫升。","duration":"最近上报制水时间：10.0秒。",
                  "holiday":"假期模式：已关闭。","mode":"出水模式：默认。"}
        self.assertEqual(set(expected),METRICS["p"])
        for q,text in expected.items():
            self.assertEqual(run(q).speech,"测试净水器"+text)
    def test_filter_thresholds_and_independent_coverage(self):
        for val in ("0","14.999"):
            self.assertIn("PPC滤芯寿命低于15%",run("replace",ppc=val).speech)
        for val in ("15","100"):
            self.assertIn("PPC滤芯当前未达",run("replace",ppc=val).speech)
        for val in ("-1","101","unknown","nan"):
            self.assertIn("PPC滤芯寿命数据不可用",run("replace",ppc=val).speech)
        self.assertIn("PPC滤芯剩余数据不可用，RO滤芯剩余15.0%",run("filters",ppc="unknown").speech)
    def test_independent_fault_evidence(self):
        for f,b in [("1","unknown"),("unknown","2"),("0","2"),("-1","0")]:
            r=run("fault",fault=f,bits=b)
            self.assertIn("设备报告异常",r.speech)
            self.assertTrue(next(o for o in r.observations if o.metric=="result.fault").value)
        for f,b in [("0","unknown"),("unknown","0"),("unknown","unavailable")]:
            self.assertIn("数据不可用",run("fault",fault=f,bits=b).speech)
        self.assertIn("设备未报告故障",run("fault",fault="0",bits="0").speech)
    def test_no_safety_inference_or_fake_values(self):
        for tds in ("0","12","unknown","1000"):
            self.assertIn("TDS不能单独判断饮水安全",run("tds",tds=tds).speech)
        self.assertIn("数据不可用",run("temp",temp="101").speech)
        self.assertIn("0.0毫升",run("volume",volume="0").speech)
        self.assertIn("数据不可用",run("duration",duration="-1").speech)
