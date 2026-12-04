"""Curtain presentation names must never change room identity or entity selection."""
import unittest
from datetime import date
from test_v100_provider_profiles import group,snap,all_inventory
from test_v100_home_foundation import Reader
from nexora_menu_test.discovery.provider_profiles import project
from nexora_menu_test.providers.home import provider,summary
from nexora_menu_test.providers.home.contract import Request
from nexora_menu_test.providers.home.readings import Readings
from nexora_menu_test.independent import curtain_aliases
from nexora_menu_test.registered_recognition import RegisteredRecognizer

TODAY=date(2026,12,4)

class CurtainNames(unittest.IsolatedAsyncioTestCase):
    async def test_projection_and_queries(self):
        bs=(group("home.curtain.客餐厅",{"cover":["cover.living"]},name="客厅窗帘"),
            group("home.curtain.主卧",{"cover":["cover.master"]},name="主卧遮光帘"),
            group("home.environment.客餐厅",{"temp":["sensor.temp"]}))
        p=project(snap(*bs),all_inventory(bs))
        self.assertEqual(p.home.data["curtains"]["客餐厅"],"cover.living")
        self.assertEqual(p.home.data["climate"]["客餐厅"]["temp"],"sensor.temp")
        r=Reader()
        r.values={"cover.living":("open",{"current_position":100}),"cover.master":("closed",{"current_position":0})}
        out=await provider.evaluate(Request("curtain_pos","客餐厅"),p.home,r)
        self.assertEqual(out.speech,"客厅窗帘：打开，设备报告开合位置100%。")
        self.assertEqual(tuple(e.entity_id for e in r.calls[-1][0]),("cover.living",))
        out=await provider.evaluate(Request("curtains","all"),p.home,r)
        self.assertIn("客厅窗帘：打开",out.speech)
        self.assertIn("主卧遮光帘：关闭",out.speech)
        out=await provider.evaluate(Request("curtain","主卧"),p.home,r)
        self.assertEqual(out.speech,"主卧遮光帘：关闭。")
        self.assertIn("客厅窗帘：状态未知",summary._overview_access(p.home.data,Readings({})))
        self.assertIn("次卧窗帘：状态未知",summary._overview_access(p.home.data,Readings({})))
        index=RegisteredRecognizer(curtain_aliases=curtain_aliases(p))
        self.assertEqual(index.recognize("主卧遮光帘状态",TODAY).capability,index.recognize("主卧窗帘状态",TODAY).capability)
        self.assertEqual(index.recognize("客厅窗帘开了多少",TODAY).status,"matched")

    def test_alias_collision_does_not_select_one_role(self):
        index=RegisteredRecognizer(curtain_aliases=(("共享窗帘","主卧"),("共享窗帘","次卧")))
        self.assertEqual(index.recognize("共享窗帘状态",TODAY).status,"ambiguous")
        index=RegisteredRecognizer(curtain_aliases=(("客厅窗帘","主卧"),))
        self.assertEqual(index.recognize("客厅窗帘状态",TODAY).status,"ambiguous")

    def test_invalid_alias_is_not_a_template(self):
        index=RegisteredRecognizer(curtain_aliases=(("{bad}","主卧"),))
        self.assertEqual(index.recognize("主卧窗帘状态",TODAY).status,"matched")
