"""RC.3 activity-focused overview: real provider, role selection and composition."""
import unittest
from test_v100_home_foundation import Reader,fixture
from home_profiles import profile
from nexora_menu_test.providers.home import bindings,contract,provider
from nexora_menu_test.providers.appliances.provider import build_bindings
from nexora_menu_test.reply_format import polish_native_reply

OVERVIEW=contract.Request("overview","all")
HH="sensor.washer_hours"
MM="sensor.washer_minutes"

class RC3Overview(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.data=fixture()
        self.reader=Reader()
        self.home=bindings.build(self.data,self.reader)
        self.w=self.data["app"]["w"]
        self.apps=build_bindings((("w","测试洗衣机",tuple((k,self.w[k]) for k in ("power","phase","cycle","mode"))+(("hh",HH),("mm",MM))),),self.reader)

    async def render(self,mode="normal",updates=None,apps=None):
        self.reader.values=profile(self.data,mode)
        self.reader.values.update(updates or {})
        self.reader.calls.clear()
        result=await provider.evaluate_overview(OVERVIEW,self.home,self.reader,self.apps if apps is None else apps)
        self.assertEqual(len(self.reader.calls),1)
        self.assertNotIn(self.data["heater"],{r.entity_id for r in self.reader.calls[0][0]})
        return result.speech

    async def test_normal_five_sections_no_idle_appliances_or_powered_on_heater(self):
        d=self.data
        got=await self.render(updates={d["heater"]:("on",{})})
        expected=("全屋概况\n\n👨‍👩‍👧‍👦 家庭成员（Wi-Fi）\n已连接：爸爸、奶奶\n未连接：妈妈\n未配置：爷爷"
                  "\n\n🔒 入户门锁\n入户门状态：已上锁\n\n🪟 开合状态\n主卧窗帘：已关闭\n次卧窗帘：已关闭\n客餐厅窗帘：已关闭\n马桶盖：已合上"
                  "\n\n💡 灯光\n15组灯具均已关闭"
                  "\n\n🌡️ 室内环境\n平均温度：20.8℃\n平均湿度：55%")
        self.assertEqual(got,expected)
        self.assertEqual(polish_native_reply(got,{"home.overview.overview_all","home.overview.apps_on_all"}),got)
        self.assertNotIn("安全及异常",got)

    async def test_unknown_lock_history_and_sensor_mapping(self):
        d=self.data
        got=await self.render("lock_history",{d["lid"]:("关着",{})})
        self.assertIn("入户门状态：未知\n最近记录：上锁",got)
        self.assertIn("马桶盖：已打开",got)
        self.assertTrue(got.endswith("🛡️ 安全及异常\n无法确认：入户门锁"))
        for unwanted in ("仅供参考","不代表当前状态","暂未确认到异常","未监测","洗衣机关机时"):
            self.assertNotIn(unwanted,got)
        got=await self.render("invalid")
        self.assertIn("入户门状态：未知",got)
        self.assertNotIn("最近记录",got)

    async def test_curtain_individual_partial_moving_and_unknown(self):
        c=self.data["curtains"]
        got=await self.render(updates={c["主卧"]:("open",{"current_position":50}),
                    c["次卧"]:("opening",{"current_position":23.5}),
                    c["客餐厅"]:("unavailable",{"current_position":100}),
                    self.data["lid"]:("unknown",{})})
        self.assertIn("主卧窗帘：已打开（50%）\n次卧窗帘：正在打开（23.5%）\n客餐厅窗帘：状态未知\n马桶盖：状态未知",got)
        got=await self.render(updates={c["主卧"]:("open",{"current_position":0}),
                    c["次卧"]:("closed",{"current_position":55}),
                    c["客餐厅"]:("open",{"current_position":101})})
        self.assertIn("主卧窗帘：已打开（位置0%，状态与位置不一致）",got)
        self.assertIn("次卧窗帘：已关闭（位置55%，状态与位置不一致）",got)
        self.assertNotIn("101%",got)

    async def test_active_appliances_and_key_parameters(self):
        a=self.data["app"]
        got=await self.render("all_on",{HH:("1",{}),MM:("5",{}),
                 a["m"]["main"]:("cool",{"hvac_action":"cooling","temperature":26.5}),
                 a["s"]["main"]:("heat",{"hvac_action":"heating","temperature":24})})
        for fact in ("洗衣机：洗涤中（剩余65分钟）","主卧空调：制冷中（26.5℃）","次卧空调：制热中（24℃）",
                     "浴霸：暖风、换气、吹风、杀菌运行中","餐厅风扇：运行中","净水器：制水中"):
            self.assertIn(fact,got)
        self.assertNotIn("燃气热水器",got)
        self.assertNotIn("安全及异常",got)
        self.assertIn("\n\n🤖 家电\n",got)
        self.assertLess(got.index("💡 灯光"),got.index("🤖 家电"))
        self.assertLess(got.index("🤖 家电"),got.index("🌡️ 室内环境"))

    async def test_washer_paused_reserved_completed_and_bad_time(self):
        got=await self.render("washer_paused",{HH:("0",{}),MM:("0",{})})
        self.assertIn("洗衣机：已暂停（洗涤）（剩余0分钟）",got)
        w=self.w
        got=await self.render(updates={w["power"]:("on",{}),w["phase"]:("预约运行中",{}),
              w["message"]:("无",{}),HH:("2",{}),MM:("30",{})})
        self.assertIn("洗衣机：预约等待中（预约剩余150分钟）",got)
        got=await self.render("washer_paused",{HH:("0",{}),MM:("60",{})})
        self.assertIn("洗衣机：已暂停（洗涤）",got)
        self.assertNotIn("剩余",got)
        got=await self.render(updates={w["power"]:("on",{}),w["phase"]:("结束",{}),w["message"]:("无",{})})
        self.assertNotIn("🤖 家电",got)
        self.assertNotIn("暂无家电运行",got)
        self.assertNotIn("洗衣机：",got)

    async def test_no_cross_washer_remaining_or_guessed_time(self):
        other=build_bindings((("w","其他洗衣机",(("power","switch.other"),("hh",HH),("mm",MM))),),self.reader)
        got=await self.render("all_on",{HH:("1",{}),MM:("1",{})},other)
        self.assertIn("洗衣机：洗涤中",got)
        self.assertNotIn("剩余",got)
        self.assertNotIn(HH,{r.entity_id for r in self.reader.calls[0][0]})
        self.assertNotIn(MM,{r.entity_id for r in self.reader.calls[0][0]})

    async def test_idle_unknown_airer_direction_and_stop(self):
        got=await self.render("ac_idle")
        self.assertNotIn("🤖 家电",got)
        self.assertNotIn("暂未确认有家电运行",got)
        self.assertIn("🛡️ 安全及异常",got)
        self.assertIn("次卧空调",got.split("🛡️ 安全及异常",1)[1])
        self.assertNotIn("主卧空调：",got)
        got=await self.render("airer_motion")
        self.assertIn("晾衣机：下降中",got)
        got=await self.render("airer_conflict")
        self.assertIn("无法确认：晾衣机升降",got)
        self.assertNotIn("晾衣机：下降中",got)

    async def test_safety_real_faults_low_and_partial(self):
        got=await self.render("faults")
        for fact in ("厨房检测到浸水","入户门锁门未关","浴霸报告故障：异常","晾衣机报告故障：电机故障",
                     "净水器报告故障","洗衣机异常阶段：故障"):
            self.assertIn(fact,got)
        got=await self.render("low")
        self.assertIn("住所A电费余额过低24.99元",got)
        self.assertIn("住所B电费余额不足25.00元",got)
        self.assertIn("PPC滤芯寿命14.99%，建议更换",got)
        got=await self.render("partial")
        for fact in ("2个有效监测区域平均温度","2个有效监测区域平均湿度","数据不可用：主卧","数据不可用：次卧","阳台水浸"):
            self.assertIn(fact,got)
        self.assertNotIn("未监测",got)
        got=await self.render("missing")
        self.assertNotIn("暂无家电运行",got)
        self.assertIn("温度数据不可用",got)
        self.assertIn("安全及异常",got)

    async def test_rc6_sections_and_unknown_with_active_appliance(self):
        d=self.data
        a=d["app"]
        got=await self.render("lock_history",{
            a["m"]["main"]:("cool",{"hvac_action":"cooling","temperature":26}),
            a["s"]["main"]:("unavailable",{}),
        })
        parts=got.split("\n\n")
        self.assertEqual([x.split("\n",1)[0] for x in parts],[
            "全屋概况","👨‍👩‍👧‍👦 家庭成员（Wi-Fi）","🔒 入户门锁","🪟 开合状态",
            "💡 灯光","🤖 家电","🌡️ 室内环境","🛡️ 安全及异常"])
        self.assertEqual(parts[2],"🔒 入户门锁\n入户门状态：未知\n最近记录：上锁")
        self.assertIn("马桶盖：",parts[3])
        self.assertNotIn("入户门",parts[3])
        self.assertIn("主卧空调：制冷中（26℃）",parts[5])
        self.assertIn("无法确认：次卧空调",parts[5])
        self.assertNotIn("暂无家电运行",got)

    async def test_standalone_queries_keep_rc2_contract(self):
        self.reader.values=profile(self.data,"all_on")
        result=await provider.evaluate(contract.Request("lid","all"),self.home,self.reader)
        self.assertEqual(result.speech,"马桶盖：打开。")
        result=await provider.evaluate(contract.Request("apps_on","all"),self.home,self.reader)
        self.assertIn("燃气热水器已开启（不代表燃烧中）",result.speech)
        result=await provider.evaluate(contract.Request("alerts","all"),self.home,self.reader)
        self.assertIn("未监测窗户、实时烟雾和燃气泄漏；洗衣机关机时不判断故障。",result.speech)

    async def test_composition_does_not_reinsert_powered_devices_or_hide_error(self):
        from test_scene_response import MenuResponseTests
        helper=MenuResponseTests()
        helper.setUp()
        first=await self.render()
        powered="已确认开启或运行的项目：燃气热水器已开启（不代表燃烧中）；不含灯光、窗帘。"
        result=helper.result("home.overview",[("ok",first),("ok",powered)])
        self.assertEqual(result.text,first)
        self.assertTrue(result.primary_completed)
        result=helper.result("home.overview",[("ok",first),("error","","读取失败")])
        self.assertIn("读取失败",result.text)
        self.assertFalse(result.primary_completed)
