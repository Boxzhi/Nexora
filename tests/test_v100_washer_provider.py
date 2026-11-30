import unittest
from datetime import datetime,timezone
import test_menu
from nexora_menu_test.providers.appliances.washer import evaluate,classify,ACTIVE,COMPLETE
from nexora_menu_test.providers.appliances.contract import METRICS
from nexora_menu_test.providers.appliances.readings import Readings,RoleSnapshot
from nexora_menu_test.providers.appliances.result import Report
from nexora_menu_test.data_access.entity_reader import EntitySnapshot
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.core.targets import TargetRef,TargetKind
from nexora_menu_test.core.quality import DataQuality

NOW=datetime(2026,11,30,tzinfo=timezone.utc)
T=TargetRef(TargetKind.DEVICE,"washer-test")
NAME="测试洗衣机"
DEFAULT=dict(power="on",cycle="on",phase="洗涤",mode="启动",program="混合2",
    hh="1",mm="5",door="off",lock="on",child="off",message="无",
    temp="30",spin="800",rinse="2",detergent="有",softener="无",
    water="20",energy="0.15",totalwater="20539",totalenergy="107",cycles="645")

def run(q,**changes):
    states={**DEFAULT,**changes}
    roles={}
    for k,v in states.items():
        ref=EntityRef("sensor.test_"+k)
        roles[k]=RoleSnapshot(ref,EntitySnapshot(ref,v,{},last_updated=NOW))
    return evaluate(NAME,q,Report(Readings(roles),T,q,NOW))

class WasherTests(unittest.TestCase):
    def test_all_19_metrics_with_active_state(self):
        expected={
          "status":"正在运行，程序：混合2。","power":"已开机。",
          "program":"设备报告程序：混合2。","phase":"洗涤阶段：洗涤。",
          "remaining":"正在运行，设备报告剩余时间：65分钟。",
          "door":"筒门：关闭。","lock":"筒门锁：已锁定。","child":"童锁：已关闭。",
          "fault":"设备提示：无当前提示（不代表完整故障诊断）。",
          "temp":"设定洗涤水温：30.0℃。","spin":"设定脱水转速：800.0转/分钟。",
          "rinse":"剩余漂洗：2.0次。","detergent":"洗涤剂余量：有。","softener":"柔顺剂余量：已用完。",
          "water":"本次周期用水：20.0升。","energy":"本次周期用电：0.15度。",
          "totalwater":"设备报告累计用水：20539.0升。","totalenergy":"设备报告累计用电：107.0度。",
          "cycles":"设备报告累计洗涤周期：645.0次。"}
        self.assertEqual(set(expected),METRICS["w"])
        for q,text in expected.items():
            with self.subTest(q=q):
                self.assertEqual(run(q).speech,NAME+text)
    def test_off_retains_lifetime_but_not_cycle_values(self):
        for q in METRICS["w"]:
            r=run(q,power="off")
            if q in {"totalwater","totalenergy","cycles"}:
                self.assertEqual(r.speech,run(q).speech)
                self.assertNotIn("input.power",{o.metric for o in r.observations})
            elif q in {"status","power"}:
                self.assertEqual(r.speech,NAME+"已关机。")
            else:
                self.assertEqual(r.speech,NAME+"已关机，无法确认当前数据。")
                self.assertEqual(r.limitations[0].code,"power_off")
    def test_state_priority_and_all_phases(self):
        for p in ACTIVE:
            self.assertEqual(classify(p,"on","启动")[0],"正在运行")
            self.assertEqual(classify(p,"on","暂停")[0],"已暂停")
            self.assertEqual(classify(p,"off","启动")[0],"状态待同步，暂无法确认")
        for p in COMPLETE:
            self.assertEqual(classify(p,"off","unknown")[0],"已完成")
        self.assertEqual(classify("错误结束","on","启动"),("异常：错误结束",True))
        self.assertEqual(classify("预约运行中","off","unknown")[0],"预约等待")
        self.assertEqual(classify("待机/未启动","off","unknown")[0],"待机")
    def test_remaining_bounds_and_integer_rules(self):
        for h,m in [("256","0"),("0","60"),("1.5","5"),("0","-1"),("nan","1"),("1","unknown")]:
            self.assertIn("数据不可用",run("remaining",hh=h,mm=m).speech)
        self.assertIn("15359分钟",run("remaining",hh="255",mm="59").speech)
        self.assertIn("预约剩余时间",run("remaining",phase="预约运行中").speech)
        self.assertNotIn("分钟",run("remaining",phase="结束").speech)
    def test_cycle_gating_and_fault(self):
        for q in ("water","energy","rinse"):
            self.assertIn("无法确认本次周期数据",run(q,phase="待机/未启动",cycle="off").speech)
            self.assertNotIn("无法确认",run(q,phase="结束",cycle="off").speech)
        self.assertIn("异常阶段：故障；",run("fault",phase="故障").speech)
        self.assertIn("未加热设置",run("temp",temp="0").speech)
        self.assertIn("当前选定程序",run("program",phase="待机/未启动",cycle="off").speech)
    def test_quality_and_sources_not_fabricated(self):
        r=run("energy",energy="unknown")
        o=next(o for o in r.observations if o.metric=="result.energy")
        self.assertIsNone(o.value)
        self.assertEqual(o.quality,DataQuality.UNKNOWN)
        r=run("totalenergy",totalenergy="0",power="off")
        o=next(o for o in r.observations if o.metric=="result.totalenergy")
        self.assertEqual(o.value,0)
        self.assertEqual(o.unit,"度")
        self.assertEqual(o.source.id,"sensor.test_totalenergy")
