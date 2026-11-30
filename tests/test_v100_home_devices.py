import unittest
from test_v100_home_foundation import fixture,Reader
from nexora_menu_test.providers.home import bindings,access,environment,presence,battery
from nexora_menu_test.providers.home.contract import Request
from nexora_menu_test.providers.home.readings import read
class HomeDevices(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.d=fixture()
        self.reader=Reader()
        self.b=bindings.build(self.d,self.reader)
    def put(self,e,v,**attrs):
        self.reader.values[e]=(str(v),attrs)
    async def query(self,module,q,t="all"):
        r=await read(self.reader,self.b,self.b.refs)
        return module.evaluate(Request(q,t),self.b.data,r)
    async def test_lock_current_vs_event(self):
        self.put(self.d["lock"],"unknown")
        self.put(self.d["lockevent"],"2026-11-30T18:00:00+08:00",锁动作=1)
        self.assertEqual(await self.query(access,"lock"),"入户门锁：状态无法确认；最近一次事件为上锁（历史记录，不代表当前状态）。")
        self.assertEqual(await self.query(access,"door"),"入户门：状态无法确认。")
        self.put(self.d["lock"],"已上锁，反锁：1，童锁：0")
        self.assertEqual(await self.query(access,"door"),"入户门：门锁报告已上锁，未配置独立入户门磁。")
        self.assertEqual(await self.query(access,"deadbolt"),"门锁反锁：已开启。")
        self.assertEqual(await self.query(access,"childlock"),"门锁童锁：未开启。")
    async def test_cover_lid_heater_semantics(self):
        self.put(self.d["curtains"]["主卧"],"open",current_position=0)
        self.assertEqual(await self.query(access,"curtain_pos","主卧"),"主卧窗帘：打开，设备报告开合位置0%。")
        self.put(self.d["lid"],"关着")
        self.put(self.d["heater"],"on")
        self.assertEqual(await self.query(access,"lid"),"马桶盖：打开。")
        self.assertEqual(await self.query(access,"heater"),"燃气热水器：已开启（不代表燃烧中）。")
    async def test_climate_range_ties_and_partial(self):
        for n,temp in (("主卧",20.1),("次卧",20.2),("客餐厅",81)):
            self.put(self.d["climate"][n]["temp"],temp)
        self.assertEqual(await self.query(environment,"temp_avg"),"2个有效监测区域平均温度：20.2℃；数据不可用：客餐厅。")
        self.put(self.d["climate"]["主卧"]["temp"],20.2)
        self.assertEqual(await self.query(environment,"temp_max"),"温度最高的有效监测区域：主卧、次卧，20.2℃；数据不可用：客餐厅。")
        self.put(self.d["app"]["b"]["main"],"off",current_temperature=26)
        self.assertEqual(await self.query(environment,"temp","卫生间"),"卫生间浴霸报告温度：26℃（非独立实时室温）。")
    async def test_presence_duration_and_zero_lux(self):
        i=self.d["rooms"]["玄关"]
        self.put(i["presence"],"有人_255")
        self.put(i["present"],12.5)
        self.put(i["absent"],3)
        self.put(i["lux"],0)
        self.assertEqual(await self.query(presence,"duration","玄关"),"玄关：检测到人体，设备报告已持续12.5分钟。")
        self.assertEqual(await self.query(presence,"duration_absent","玄关"),"玄关：检测到人体，当前没有持续的无人状态。")
        self.assertEqual(await self.query(presence,"lux","玄关"),"玄关光照度：0勒克斯。")
        for bad in ("有人_256","有人_01","有人_02","有人_1"):
            self.put(i["presence"],bad)
            self.assertEqual(await self.query(presence,"duration","玄关"),"玄关：状态无法确认，持续时间数据不可用。")
        j=self.d["rooms"]["卫生间"]
        self.put(j["presence"],"NoOne")
        self.put(j["absent"],0)
        self.assertEqual(await self.query(presence,"duration","卫生间"),"卫生间：未检测到人体，设备报告已持续0分钟。")
    async def test_battery_threshold(self):
        for e in self.d["batteries"].values():
            self.put(e,20)
        self.assertEqual(await self.query(battery,"battery_low"),"暂无电量低于20%的智能家居设备。")
        name=next(iter(self.d["batteries"]))
        self.put(self.d["batteries"][name],0)
        self.assertEqual(await self.query(battery,"battery_low"),"低电量："+name+"0%。")
