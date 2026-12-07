"""Focused presentation regressions; no live or private household data."""
import unittest
import test_scene_response
from nexora_menu_test.reply_format import polish_native_reply

def washer(*metrics):
    return {"appliance.washer."+m for m in metrics}

class V111ReplyStyle(unittest.TestCase):
    def test_active_washer_progress_all_five_outcomes(self):
        raw=("海尔洗衣机 · 当前洗衣进度\n\n正在运行，程序：速洗/快速洗。\n已开机。\n"
             "设备报告程序：速洗/快速洗。\n洗涤阶段：漂洗排水。\n正在运行，设备报告剩余时间：10分钟。")
        ids=washer("status","power","program","phase","remaining")
        got=polish_native_reply(raw,ids)
        self.assertEqual(got,"海尔洗衣机 · 当前洗衣进度\n\n运行状态：运行中\n洗涤程序：速洗\n当前阶段：漂洗排水\n剩余时间：10分钟")
        self.assertEqual(polish_native_reply(got,ids),got)
        for changed in (raw.replace("设备报告程序：速洗/快速洗","设备报告程序：混合"),
                        raw.replace("已开机。","已关机。"),
                        raw+"\n查询未完成。"):
            self.assertEqual(polish_native_reply(changed,ids),changed)

    def test_pause_reservation_completion_and_unavailable(self):
        ids=washer("status","power","program","phase","remaining")
        for status,phase,tail,expected in (
            ("已暂停","洗涤","已暂停，设备报告剩余时间：数据不可用。","运行状态：已暂停\n洗涤程序：混合\n当前阶段：洗涤\n剩余时间：数据不可用"),
            ("预约等待","预约运行中","预约等待，预约剩余时间：60分钟。","运行状态：预约等待中\n洗涤程序：混合\n当前阶段：预约运行中\n预约剩余时间：60分钟"),
            ("已完成","结束","已完成。","运行状态：已完成\n洗涤程序：混合\n当前阶段：结束")):
            raw=f"海尔洗衣机 · 当前洗衣进度\n\n{status}，程序：混合。\n已开机。\n设备报告程序：混合。\n洗涤阶段：{phase}。\n{tail}"
            self.assertEqual(polish_native_reply(raw,ids),"海尔洗衣机 · 当前洗衣进度\n\n"+expected)

    def test_washer_field_scenes(self):
        cases=(
            (washer("temp","spin","rinse"),"洗涤参数","设定洗涤水温：未加热设置。\n设定脱水转速：800转/分钟。\n剩余漂洗：2次。","设定水温：不加热\n脱水转速：800转/分钟\n剩余漂洗：2次"),
            (washer("door","lock","child"),"筒门及锁状态","筒门：关闭。\n筒门锁：已锁定。\n童锁：状态未知。","筒门：已关闭\n筒门锁：已锁定\n童锁：状态未知"),
            (washer("detergent","softener"),"洗涤剂余量","洗涤剂余量：有。\n柔顺剂余量：已用完。","洗涤剂：有剩余\n柔顺剂：已用完"),
            (washer("water","energy","totalwater","totalenergy","cycles"),"用水用电统计","本次周期用水：23升。\n本次周期用电：0.03度。\n设备报告累计用水：1000升。\n设备报告累计用电：10.95度。\n设备报告累计洗涤周期：30次。","本次洗衣\n用水量：23升\n用电量：0.03度\n\n累计统计\n用水量：1000升\n用电量：10.95度\n洗涤次数：30次"),
        )
        for ids,title,raw,expected in cases:
            with self.subTest(title=title):
                head="海尔洗衣机 · "+title+"\n\n"
                self.assertEqual(polish_native_reply(head+raw,ids),head+expected)
                self.assertEqual(polish_native_reply(head+raw+"\n查询未完成。",ids),head+raw+"\n查询未完成。")
        self.assertEqual(polish_native_reply("海尔洗衣机设备提示：柔顺剂用完。",washer("fault")),
                         "海尔洗衣机 · 故障及提醒\n\n柔顺剂已用完")
        abnormal="海尔洗衣机异常阶段：排水故障；设备提示：柔顺剂用完。"
        self.assertEqual(polish_native_reply(abnormal,washer("fault")),abnormal)

    def test_light_active_parameters_and_unknown_shape(self):
        ids={"lights.fixtures.living_ceiling."+m for m in ("single_state","brightness","temperature")}
        raw="示例灯\n\n状态：已开启。\n示例灯当前亮度为50%。\n示例灯当前色温为4000 K。"
        self.assertEqual(polish_native_reply(raw,ids),"示例灯\n\n状态：已开启\n亮度：50%\n色温：4000 K")
        unknown=raw.replace("示例灯当前色温为4000 K。","另一盏灯当前色温为4000 K。")
        self.assertEqual(polish_native_reply(unknown,ids),unknown)

    def test_lock_only_never_infers_physical_closed(self):
        ids={"home.access.door."+m for m in ("door_all","lock_all","deadbolt_all","childlock_all")}
        raw="门锁及窗帘 · 入户门状态\n\n入户门：门锁报告已上锁，未配置独立入户门磁。\n入户门锁：已上锁。\n门锁反锁：未开启。\n门锁童锁：未开启。"
        self.assertEqual(polish_native_reply(raw,ids),"入户门状态\n\n入户门锁：已上锁\n入户门开合：无法独立确认（未配置门磁）\n反锁：未开启\n童锁：未开启")
        got=polish_native_reply(raw.replace("入户门锁：已上锁。","入户门锁：状态无法确认。"),ids)
        self.assertIn("门锁报告已上锁",got)
        self.assertIn("状态无法确认",got)
