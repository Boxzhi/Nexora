"""RC.2 final reply presentation tests; source/provider contracts stay frozen."""
import unittest
import test_scene_response
from nexora_menu_test.reply_format import polish_native_reply

SUMMARY={"utility.summary.all.balances_all","utility.summary.all.debts_all","utility.summary.all.low_all"}

class RC2ReplyStyleTests(unittest.TestCase):
    def test_normal_low_debt_unknown(self):
        raw=("全部账户 · 账户概况\n\n示例甲电费：71.98元\n当前无欠费（按余额判断）；余额正常\n\n"
             "示例乙电费：32.50元\n当前无欠费（按余额判断）；低于50元，建议适时充值\n\n"
             "燃气费：64.22元\n欠费18.50元；余额正常\n\n水费：数据不可用\n欠费情况暂无法确认；暂无法判断")
        got=polish_native_reply(raw,SUMMARY)
        self.assertTrue(got.startswith("全部账户概况\n\n"))
        self.assertIn("示例甲电费余额：71.98元",got)
        self.assertIn("示例乙电费余额：32.50元（余额不足）",got)
        self.assertIn("燃气费欠费：18.50元",got)
        self.assertIn("水费余额暂不可用；欠费情况暂无法确认",got)
        self.assertNotIn("64.22元",got)
        self.assertNotIn("余额正常",got)
        self.assertEqual(polish_native_reply(got,SUMMARY),got)
    def test_no_debt_inference_and_unrecognized_shapes(self):
        for value in ("全部账户 · 账户概况\n\n水费：-18.00元\n当前无欠费；余额正常",
                      "全部账户 · 账户概况\n\n水费：18.00元\n未知欠费状态；余额正常"):
            self.assertEqual(polish_native_reply(value,SUMMARY),value)
        self.assertEqual(polish_native_reply("华润燃气账户余额：-18.00元。",{"utility.gas.basic.balance"}),"燃气费余额：-18.00元")
        self.assertEqual(polish_native_reply("水费：欠费18.00元。",{"utility.water.debt"}),"水费：欠费18.00元。")
    def test_single_account_keep_update_and_explicit_debt(self):
        value="示例甲 · 账户余额\n\n示例甲电费余额：-18.00元。\n示例甲电费：欠费18.00元。\n示例甲电费余额记录更新时间：2026-12-03 07:00:00。"
        ids={"utility.electric.j.basic."+m for m in ("balance","debt","update")}
        self.assertEqual(polish_native_reply(value,ids),"示例甲电费欠费：18.00元\n更新时间：2026-12-03 07:00:00")
        value="水费 · 账户余额\n\n抚州公用水务账户余额：93.92元。\n抚州公用水务：欠费12.50元。"
        self.assertEqual(polish_native_reply(value,{"utility.water.balance","utility.water.debt"}),"水费欠费：12.50元")
    def test_zero_balance_and_independent_missing_balance(self):
        value="全部账户 · 账户概况\n\n水费：0.00元\n当前无欠费；低于25元，建议尽快充值\n\n燃气费：数据不可用\n欠费5.00元；暂无法判断"
        got=polish_native_reply(value,SUMMARY)
        self.assertIn("水费余额：0.00元（余额过低，请及时充值）",got)
        self.assertIn("燃气费欠费：5.00元（余额暂不可用）",got)
    def test_missing_bill_pair_does_not_erase_partial_data(self):
        ids={"utility.electric.j.history.h_month_usage.h_month_usage_current","utility.electric.j.history.h_month_cost.h_month_cost_current"}
        value="示例甲 · 月度账单查询 · 本月\n\n示例甲2026年12月用电量：暂无该月正式账单。\n示例甲2026年12月电费：暂无该月正式账单。"
        self.assertEqual(polish_native_reply(value,ids),"示例甲2026年12月账单\n\n暂无该月正式账单")
        partial=value.replace("用电量：暂无该月正式账单","用电量：5.69度（截至2026-12-01，1天有效记录）")
        self.assertIn("5.69度",polish_native_reply(partial,ids))
        self.assertIn("电费：账单未出",polish_native_reply(partial,ids))
    def test_all_off_only_when_complete(self):
        ids={"lights.rooms.ke_ting."+m for m in ("total","list_on","list_off","offline")}
        value="客厅 · 照明状态\n\n灯具总数：3组\n已开启：0组\n已关闭：3组（灯A、灯B、灯C）\n离线检查：暂未检测到不可用灯具。"
        self.assertEqual(polish_native_reply(value,ids),"客厅照明状态\n\n3组灯具均已关闭\n未发现异常灯具")
        partial=value.replace("3组（灯A、灯B、灯C）","2组（灯A、灯B）").replace("暂未检测到不可用灯具","1组灯具不可用：灯C")
        self.assertIn("1组灯具不可用：灯C",polish_native_reply(partial,ids))
    def test_family_door_environment_safety_keep_scope(self):
        value=("全屋概况\n\n家庭成员\n家庭Wi-Fi：1位成员的设备已连接：成员甲；1位未连接：成员乙；状态无法确认：成员丙；未配置：成员丁。Wi-Fi仅供在家判断参考。"
               "\n\n门锁\n入户门锁：状态无法确认；最近一次事件为上锁（历史记录，不代表当前状态）。"
               "\n\n家电\n已监测家电运行：无；热水器燃烧状态未统计。\n已确认开启或运行的项目：燃气热水器已开启（不代表燃烧中）；不含灯光、窗帘。"
               "\n\n室内环境\n3个有效监测区域平均温度：21.4℃。3个有效监测区域平均湿度：67.7%。"
               "\n\n安全及异常\n未确认到异常，但部分项目无法核实；数据不可用：入户门锁。未监测窗户、实时烟雾和燃气泄漏；洗衣机关机时不判断故障。")
        got=polish_native_reply(value,{"home.overview.overview_all","home.overview.apps_on_all"})
        for fact in ("已连接（1人）：成员甲","状态未知（1人）：成员丙","未配置（1人）：成员丁",
                     "以上为家庭 Wi-Fi 连接状态","当前状态","正在运行：未确认有设备运行","已开启：燃气热水器（不代表燃烧中）",
                     "未统计热水器燃烧状态","平均温度：21.4℃","平均湿度：67.7%",
                     "无法确认：入户门锁","未监测：窗户、实时烟雾、燃气泄漏","洗衣机关机时不判断故障"):
            self.assertIn(fact,got)
    def test_presence_duration_without_rounding_or_presence_inference(self):
        ids={"home.presence.bathroom.duration_bathroom"}
        self.assertEqual(polish_native_reply("卫生间：未检测到人体，设备报告已持续193分钟。",ids),"卫生间：无人，已持续3小时13分钟。")
        self.assertEqual(polish_native_reply("卫生间：状态无法确认，持续时间数据不可用。",ids),"卫生间：状态无法确认，持续时间数据不可用。")
    def test_appliances_preserve_estimates_and_safety(self):
        value="米家净水器 · 滤芯健康\n\nPPC滤芯：剩余89%，设备估计剩余648天\n当前未达更换提醒阈值\n\nRO滤芯：剩余0%，设备估计剩余0天\n寿命低于15%，建议更换"
        got=polish_native_reply(value,{"appliance.purifier.filters","appliance.purifier.days","appliance.purifier.replace"})
        self.assertIn("PPC滤芯：剩余89%（预计648天）",got)
        self.assertIn("RO滤芯：剩余0%（预计0天）",got)
        self.assertIn("寿命低于15%，建议更换",got)
        tds="设备报告出水TDS：5.0（TDS不能单独判断饮水安全）。"
        self.assertEqual(polish_native_reply(tds,{"appliance.purifier.tds"}),tds)
        self.assertEqual(polish_native_reply("原样回复",{"appliance.washer.status","home.overview.overview_all"}),"原样回复")
