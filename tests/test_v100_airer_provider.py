import unittest
from datetime import datetime,timezone
import test_menu
from nexora_menu_test.providers.appliances.airer import evaluate,event_timestamp,POS_ATTR
from nexora_menu_test.providers.appliances.contract import METRICS
from nexora_menu_test.providers.appliances.result import Report
from nexora_menu_test.providers.appliances.readings import Readings,RoleSnapshot
from nexora_menu_test.core.targets import TargetKind,TargetRef
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.data_access.entity_reader import EntitySnapshot

NOW=datetime(2026,11,30,tzinfo=timezone.utc)
DEFAULT=dict(main="open",final="2026-01-01T00:00:00+00:00",
             moving="2026-01-01T00:01:00+00:00",speed="1",upper="5",lower="95",
             fault="无故障",light="off")
ATTRS={"final":{"event_type":"最终位置上报",POS_ATTR:30},
       "moving":{"event_type":"位置上报",POS_ATTR:45}}

def run(q,attrs=None,**changes):
    roles={}
    for k,v in {**DEFAULT,**changes}.items():
        ref=EntityRef("sensor.test_"+k)
        a=(ATTRS if attrs is None else attrs).get(k,{})
        roles[k]=RoleSnapshot(ref,EntitySnapshot(ref,v,a))
    return evaluate("测试晾衣架",q,Report(Readings(roles),TargetRef(TargetKind.DEVICE,"airer"),q,NOW))

class AirerTests(unittest.TestCase):
    def test_all_five_metrics(self):
        expected={"status":"正在下降，最近上报位置45.0%。","position":"最近上报位置：45.0%。",
                  "limits":"行程限位：上限位5.0%，下限位95.0%。",
                  "light":"照明：已关闭。","fault":"故障：设备未报告故障。"}
        self.assertEqual(set(expected),METRICS["a"])
        for q,text in expected.items():
            self.assertEqual(run(q).speech,"测试晾衣架"+text)
    def test_timestamp_precedence_equal_and_timezone(self):
        for stamp in ("2026-01-01T00:00:00+00:00","2026-01-01T08:00:00+08:00","2025-12-31T23:59:59Z"):
            self.assertIn("30.0%",run("position",moving=stamp).speech)
        self.assertIsNone(event_timestamp("unknown"))
        self.assertIsNone(event_timestamp("not a date"))
    def test_validated_event_type_and_position(self):
        for value in (True,False,-1,101,"unknown",float("nan")):
            a={**ATTRS,"moving":{"event_type":"位置上报",POS_ATTR:value}}
            self.assertIn("30.0%",run("position",attrs=a).speech)
        a={**ATTRS,"moving":{"event_type":"错误类型",POS_ATTR:45}}
        self.assertIn("30.0%",run("position",attrs=a).speech)
        self.assertIn("暂无法确认",run("position",attrs={}).speech)
    def test_direction_is_not_inferred_from_speed_alone(self):
        a={**ATTRS,"moving":{"event_type":"位置上报",POS_ATTR:10}}
        self.assertIn("正在上升",run("status",attrs=a).speech)
        self.assertIn("正在移动",run("status",attrs={"moving":ATTRS["moving"]}).speech)
        self.assertIn("停止状态暂无法确认",run("status",speed="0").speech)
        self.assertIn("停止状态暂无法确认",run("status",speed="-1").speech)
    def test_limits_and_fault_precedence(self):
        a={**ATTRS,"final":{"event_type":"最终位置上报",POS_ATTR:5}}
        self.assertIn("上限位",run("status",attrs=a,speed="0",moving="unknown").speech)
        a={**ATTRS,"final":{"event_type":"最终位置上报",POS_ATTR:95}}
        self.assertIn("下限位",run("status",attrs=a,speed="0",moving="unknown").speech)
        self.assertIn("数据不可用",run("limits",upper="50",lower="50").speech)
        self.assertIn("报告故障：测试故障",run("status",fault="测试故障").speech)
        self.assertIn("数据不可用",run("status",main="unavailable",fault="测试故障").speech)
        self.assertIn("测试故障",run("fault",main="unavailable",fault="测试故障").speech)
