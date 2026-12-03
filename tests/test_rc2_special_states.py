"""Additional boundary contracts for approved dynamic presentation rules."""
import unittest
import test_scene_response
from nexora_menu_test.reply_format import polish_native_reply,polish_local_reply

class RC2SpecialStates(unittest.TestCase):
    def test_balance_threshold_edges(self):
        ids={"utility.electric.j.basic.balance"}
        for amount,suffix in (("0.00","（余额过低，请及时充值）"),("24.99","（余额过低，请及时充值）"),("25.00","（余额不足）"),("49.99","（余额不足）"),("50.00","")):
            with self.subTest(amount=amount):
                got=polish_native_reply("示例电费余额："+amount+"元。",ids,presentation={"utility.electric.j.basic.balance":{"balance_update":"2031-12-01 08:00:00"}})
                self.assertEqual(got,"示例电费余额："+amount+"元"+suffix+"\n更新时间：2031-12-01 08:00:00")
    def test_presence_mixed_missing(self):
        ids={"home.presence.presence_all_all","home.presence.lux_all_all","home.presence.lux_max_all","home.presence.lux_min_all"}
        raw="人体感应及光照 · 全屋感应概况\n\n玄关：未检测到人体\n客厅：检测到人体\n阳台：状态无法确认。\n玄关：0 lx\n客厅：28 lx\n阳台：数据不可用。\n最高光照（有效区域）：客厅 28 lx\n最低光照（有效区域）：玄关 0 lx"
        self.assertEqual(polish_native_reply(raw,ids),"全屋感应概况\n\n玄关：0 lx\n客厅：28 lx · 有人\n阳台：光照暂不可用 · 状态未知\n\n最高光照（有效区域）：客厅 28 lx\n最低光照（有效区域）：玄关 0 lx")
    def test_single_room_unknown_and_zero(self):
        ids={"home.presence.entry.presence_entry","home.presence.entry.lux_entry","home.presence.entry.duration_entry"}
        raw="人体感应及光照 · 玄关\n\n玄关：状态无法确认。\n玄关：状态无法确认，持续时间数据不可用。\n玄关光照度：0 lx。"
        self.assertEqual(polish_native_reply(raw,ids),"玄关感应及光照\n\n光照度：0 lx\n人体感应：状态未知\n持续时间：暂不可用")
    def test_low_battery_zero_and_missing(self):
        ids={"home.battery.battery_low_all"}
        raw="低电量：门锁主电池0%、厨房传感器19%；数据不可用：阳台传感器。"
        self.assertEqual(polish_native_reply(raw,ids),"低电量设备\n\n门锁主电池：0%（低电量）\n厨房传感器：19%（低电量）\n电量暂不可用：阳台传感器")
    def test_fully_on_and_mixed_lights(self):
        ids={"lights.rooms.ke_ting."+m for m in ("total","list_on","list_off","offline")}
        for on,off,expected in (("2组（灯A、灯B）","0组","客厅照明状态\n\n2组灯具均已开启\n未发现异常灯具"),("1组（灯A）","1组（灯B）","客厅照明状态\n\n灯具总数：2组\n已开启：1组\n已关闭：1组\n\n已开启灯具：灯A\n\n未发现异常灯具")):
            with self.subTest(on=on):
                raw="客厅 · 照明状态\n\n灯具总数：2组\n已开启："+on+"\n已关闭："+off+"\n离线检查：暂未检测到不可用灯具。"
                self.assertEqual(polish_native_reply(raw,ids),expected)
    def test_future_and_invalid_dates(self):
        self.assertEqual(polish_local_reply("查询日期无效，请检查年月日。","2031年13月电费"),"月份无效，请重新输入。")
        self.assertEqual(polish_local_reply("查询日期无效，请检查年月日。","2031年2月30日用电量"),"日期无效，请重新输入。")
        self.assertEqual(polish_local_reply("查询日期无效：不能查询未来日期。"),"暂不支持查询未来日期。")
