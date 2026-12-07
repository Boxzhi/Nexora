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
        self.assertEqual(polish_native_reply(raw,ids),"入户门状态\n\n入户门锁：已上锁\n反锁：未开启\n童锁：未开启")
        got=polish_native_reply(raw.replace("入户门锁：已上锁。","入户门锁：状态无法确认。"),ids)
        self.assertIn("门锁报告已上锁",got)
        self.assertIn("状态无法确认",got)


    def test_unsupported_lamp_fields_only_hidden_in_overview(self):
        ids={"lights.fixtures.living_ceiling."+m for m in ("single_state","brightness","temperature")}
        raw="示例灯\n\n状态：已开启。\n亮度调节：不支持。\n色温调节：不支持。"
        self.assertEqual(polish_native_reply(raw,ids),"示例灯：已开启")
        self.assertEqual(polish_native_reply(raw.replace("亮度调节：不支持。","示例灯当前亮度为50%。"),ids),
                         "示例灯\n\n状态：已开启\n亮度：50%")
        self.assertEqual(polish_native_reply("示例灯不支持色温调节。",{"lights.fixtures.living_ceiling.temperature"}),"示例灯不支持色温调节。")

    def test_airer_normal_moving_and_fault(self):
        ids={"appliance.airer."+m for m in ("status","position","limits","light","fault")}
        raw="米家晾衣机\n\n已升至设置的上限位（9%），电机已停止。\n最近上报位置：9%。\n行程限位：上限位9%，下限位100%。\n照明：已关闭。\n故障：设备未报告故障。"
        self.assertEqual(polish_native_reply(raw,ids),"米家晾衣机\n\n位置：9%\n照明：已关闭")
        moving=raw.replace("已升至设置的上限位（9%），电机已停止。","正在下降。").replace("最近上报位置：9%","最近上报位置：50%")
        self.assertEqual(polish_native_reply(moving,ids),"米家晾衣机\n\n正在下降\n位置：50%\n照明：已关闭")
        self.assertIn("故障：电机异常",polish_native_reply(moving.replace("设备未报告故障","电机异常"),ids))
        self.assertEqual(polish_native_reply(raw.replace("最近上报位置：9%","最近上报位置：80%"),ids),raw.replace("最近上报位置：9%","最近上报位置：80%"))

    def test_ac_mixed_blocks_and_closed_temperature(self):
        ids={"appliance.ac.all."+m for m in ("status","count","temp","target")}
        raw=("空调 · 全部空调\n\n家里已确认开启的空调有1台。\n\n主卧空调\n"
             "已开启，制冷模式，设定温度25℃，风速自动。\n设备报告室温：27℃。\n设定温度：25℃。\n\n"
             "次卧空调\n状态：已关闭\n设备报告室温：26℃\n当前无运行参数，设备报告室温可能未实时刷新。")
        expected=("全部空调 · 已开启：1台\n\n主卧空调\n状态：已开启\n运行模式：制冷\n室温：27℃\n"
                  "设定温度：25℃\n风速：自动\n\n次卧空调\n状态：已关闭\n最近上报室温：26℃")
        self.assertEqual(polish_native_reply(raw,ids),expected)
        self.assertEqual(polish_native_reply(raw.replace("设定温度：25℃。","设定温度：26℃。"),ids),raw.replace("设定温度：25℃。","设定温度：26℃。"))

    def test_active_other_appliances(self):
        fan={"appliance.fan."+m for m in ("status","light","speed","mode","natural")}
        raw="餐厅风扇\n\n已开启，风速50%，模式直吹风。\n照明：已关闭。\n风速：50%。\n运行模式：直吹风。\n自然风场景：未处于自然风模式。"
        self.assertEqual(polish_native_reply(raw,fan),"餐厅风扇\n\n风扇：已开启\n风速：50%\n运行模式：直吹风\n照明：已关闭")
        bath={"appliance.bath.sterilize","appliance.bath.steriletime"}
        self.assertEqual(polish_native_reply("米家浴霸 · 杀菌状态\n\n杀菌状态：杀菌进行中。\n杀菌剩余时间：15分钟。",bath),"浴霸杀菌状态\n\n状态：杀菌中\n剩余时间：15分钟")


    def test_ac_header_and_blank_line_contract(self):
        from nexora_menu_test.transport_format import format_query_text
        ids={"appliance.ac.all."+m for m in ("status","count","temp","target")}
        head="空调 · 全部空调\n\n家里已确认开启的空调有2台。\n\n"
        a="主卧空调\n已开启，制冷模式，设定温度25℃，风速自动。\n设备报告室温：27℃。\n设定温度：25℃。"
        b="次卧空调\n已开启，制热模式，设定温度23℃，风速低速。\n设备报告室温：20℃。\n设定温度：23℃。"
        raw=head+a+"\n\n"+b
        expected=("全部空调 · 已开启：2台\n\n主卧空调\n状态：已开启\n运行模式：制冷\n室温：27℃\n设定温度：25℃\n风速：自动"
                  "\n\n次卧空调\n状态：已开启\n运行模式：制热\n室温：20℃\n设定温度：23℃\n风速：低速")
        got=polish_native_reply(raw,ids)
        self.assertEqual(got,expected)
        self.assertEqual(polish_native_reply(got,ids),got)
        wechat=format_query_text("wechat:example:example",got)
        self.assertEqual(wechat.count("\n\n"),2)
        self.assertIn("风速：自动\n\n次卧空调\u2028状态：已开启",wechat)
        unknown=raw.replace("有2台。","有1台，另有1台状态无法确认。")
        self.assertEqual(polish_native_reply(unknown,ids),unknown)
        closed=("空调 · 全部空调\n\n家里已确认开启的空调有0台。\n\n主卧空调\n状态：已关闭\n设备报告室温：24.8℃\n\n"
                "次卧空调\n状态：已关闭\n设备报告室温：25.6℃\n\n空调关闭时无当前运行参数，设备报告室温可能未实时刷新。")
        self.assertEqual(polish_native_reply(closed,ids),
                         "全部空调 · 均已关闭\n\n主卧：24.8℃\n次卧：25.6℃\n（最近上报室温）")

    def test_light_abnormal_short_report_keeps_coverage(self):
        ids={"lights.rooms.ke_ting."+m for m in ("total","list_on","list_off","offline")}
        raw="客厅 · 照明状态\n\n灯具总数：3组\n已开启：0组\n已关闭：2组（灯A、灯B）\n离线检查：1组灯具不可用：灯C。"
        self.assertEqual(polish_native_reply(raw,ids),"客厅照明状态\n\n灯具总数：3组\n已开启0组\n\n不可用1组：灯C")
        inconsistent=raw.replace("不可用：灯C","不可用：灯B")
        self.assertIn("离线检查：1组灯具不可用：灯B。",polish_native_reply(inconsistent,ids))


    def test_actual_fixture_provider_limit_wording(self):
        ids={"lights.fixtures.living_ceiling."+m for m in ("single_state","brightness","temperature")}
        raw="示例灯\n\n状态：已开启。\n示例灯当前亮度数据不可用。\n色温调节：不支持。"
        self.assertEqual(polish_native_reply(raw,ids),"示例灯\n\n状态：已开启\n亮度：暂不可用")
        raw="示例灯\n\n状态：已开启。\n示例灯的亮度调节能力暂时无法确认。\n示例灯当前未处于色温模式，无法获取实时色温。"
        self.assertEqual(polish_native_reply(raw,ids),"示例灯\n\n状态：已开启\n亮度调节能力：未知\n色温：当前非色温模式")

    def test_airer_uncertain_stop_actual_provider_shape(self):
        ids={"appliance.airer."+m for m in ("status","position","limits","light","fault")}
        raw="米家晾衣机\n\n最近上报位置45%，停止状态暂无法确认。\n最近上报位置：45%。\n行程限位：上限位5%，下限位95%。\n照明：已关闭。\n故障：设备未报告故障。"
        self.assertEqual(polish_native_reply(raw,ids),"米家晾衣机\n\n停止状态暂无法确认\n位置：45%\n照明：已关闭")
        self.assertEqual(polish_native_reply(raw.replace("最近上报位置：45%","最近上报位置：40%"),ids),raw.replace("最近上报位置：45%","最近上报位置：40%"))

    def test_single_ac_off_temperature_preserves_recent_source(self):
        self.assertEqual(polish_native_reply("主卧空调设备报告室温：25.9℃（空调已关闭，读数可能未实时刷新）。",{"appliance.ac.master.temp"}),"主卧空调最近上报室温：25.9℃")


    def test_short_name_scene_compatibility_and_conflict(self):
        ids=washer("status","power","program","phase","remaining")
        raw=("海尔洗衣机 · 当前洗衣进度\n\n洗衣机正在运行，程序：速洗/快速洗。\n洗衣机已开机。\n"
             "洗衣机设备报告程序：速洗/快速洗。\n洗衣机洗涤阶段：漂洗排水。\n洗衣机正在运行，设备报告剩余时间：10分钟。")
        self.assertEqual(polish_native_reply(raw,ids),"海尔洗衣机 · 当前洗衣进度\n\n运行状态：运行中\n洗涤程序：速洗\n当前阶段：漂洗排水\n剩余时间：10分钟")
        conflict=raw.replace("洗衣机设备报告程序：速洗/快速洗","洗衣机设备报告程序：混合")
        self.assertEqual(polish_native_reply(conflict,ids),conflict)
        mixed=raw.replace("洗衣机已开机。","其他洗衣机已开机。")
        self.assertEqual(polish_native_reply(mixed,ids),mixed)
