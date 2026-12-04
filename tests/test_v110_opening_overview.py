"""Dynamic overview and explicit safety participation, one selected snapshot."""
import unittest
from dataclasses import replace
from test_v100_provider_profiles import all_inventory,group,snap,query
from test_v100_home_foundation import Reader
from test_v110_opening_provider import configured
from test_v100_provider_roles import inventory
from test_v100_discovery_scanner import ent
from nexora_menu_test.discovery.openings import OpeningPurpose,plan_opening_migration
from nexora_menu_test.discovery.provider_profiles import project
from nexora_menu_test.providers.home.contract import Request
from nexora_menu_test.providers.home.provider import evaluate,evaluate_overview
from nexora_menu_test.reply_format import polish_native_reply

def flags(b,**updates):
    return replace(b,options=tuple({**dict(b.options),**updates}.items()))

class OpeningOverview(unittest.IsolatedAsyncioTestCase):
    async def test_real_selection_flags_and_unknown(self):
        old=group("home.curtain.主卧",{"cover":["cover.old"]},name="主卧窗帘")
        c=configured("cover.a","儿童房窗帘")
        w=configured("binary_sensor.w","厨房窗户",OpeningPurpose.WINDOW)
        door=flags(configured("binary_sensor.d","房门",OpeningPurpose.DOOR),include_safety=True)
        lid=configured("binary_sensor.l","马桶盖",OpeningPurpose.LID)
        hidden=flags(configured("binary_sensor.h","隐藏柜门",OpeningPurpose.CABINET),include_overview=False)
        alert=flags(configured("binary_sensor.s","储藏室窗户",OpeningPurpose.WINDOW),
                    include_overview=False,include_safety=True)
        bs=(old,c,w,door,lid,hidden,alert)
        p=project(snap(*bs),all_inventory(bs))
        r=Reader()
        r.values={"cover.old":("closed",{"current_position":0}),
                  "cover.a":("open",{"current_position":65}),
                  "binary_sensor.w":("on",{}),"binary_sensor.d":("on",{}),
                  "binary_sensor.l":("off",{}),"binary_sensor.h":("on",{}),
                  "binary_sensor.s":("unavailable",{})}
        out=await evaluate_overview(Request("overview","all"),p.home,r,p.appliances)
        self.assertIn("🪟 开合状态\n主卧窗帘：已关闭\n儿童房窗帘：已打开（65%）\n厨房窗户：已打开\n房门：已打开\n马桶盖：已合上\n\n",out.speech)
        self.assertNotIn("次卧窗帘",out.speech)
        self.assertNotIn("隐藏柜门",out.speech)
        self.assertNotIn("厨房窗户未关闭",out.speech)
        self.assertIn("房门未关闭",out.speech)
        self.assertIn("储藏室窗户开合状态",out.speech)
        self.assertEqual(len(r.calls),1)
        self.assertEqual({e.entity_id for e in r.calls[0][0]},
                         {"cover.old","cover.a","binary_sensor.w","binary_sensor.d","binary_sensor.l","binary_sensor.s"})
        out=await evaluate(Request("safety","all"),p.home,r)
        self.assertEqual({e.entity_id for e in r.calls[-1][0]},{"binary_sensor.d","binary_sensor.s"})
        self.assertIn("房门未关闭",out.speech)
        self.assertIn("储藏室窗户开合状态",out.speech)
        self.assertNotIn("未监测窗户",out.speech)
        self.assertNotIn("厨房窗户",out.speech)
        out=await evaluate(Request("faults","all"),p.home,r)
        self.assertEqual(r.calls[-1][0],())
        self.assertNotIn("房门",out.speech)
        migrated=project(plan_opening_migration(snap(*bs)),all_inventory(bs))
        out=await evaluate_overview(Request("overview","all"),migrated.home,r,migrated.appliances)
        self.assertEqual(out.speech.count("主卧窗帘："),1)

    async def test_hide_empty_opening_section_and_read_only_configured_safety(self):
        b=flags(configured("binary_sensor.a","窗户A",OpeningPurpose.WINDOW),
                include_overview=False,include_safety=True)
        p=project(snap(b),inventory())
        self.assertTrue(query(p,"home.safety.safety_all").readable)
        self.assertTrue(query(p,"home.overview.overview_all").readable)
        r=Reader()
        out=await evaluate_overview(Request("overview","all"),p.home,r,p.appliances)
        self.assertNotIn("🪟 开合状态",out.speech)
        self.assertIn("窗户A开合状态",out.speech)
        self.assertEqual(r.calls[-1][0],())
        out=await evaluate(Request("safety","all"),p.home,r)
        text=polish_native_reply(out.speech,{"home.safety.safety_all"})
        self.assertIn("未监测：实时烟雾、燃气泄漏",text)
        self.assertIn("窗户A开合状态",text)
        self.assertNotIn("窗户A未关闭",text)
