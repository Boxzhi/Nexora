import unittest
import test_menu
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.discovery.scanner import EntityInfo, Inventory
from nexora_menu_test.discovery.openings import (
    OpeningKind, OpeningPurpose, ContactSemantics, discover_openings,
    target_for, validate_unique,
)
from nexora_menu_test.reply_format import polish_native_reply

def entity(eid, device_class, *, registry=None, area=None, disabled=False,
           hidden=False, category=None, available=True, platform="test"):
    return EntityInfo(EntityRef(eid, registry), eid, platform, None, area,
                      device_class, None, category, disabled, hidden, available)

class DynamicOpenings(unittest.TestCase):
    def test_independent_discovery_no_fixed_rooms(self):
        rows = (
            entity("cover.a", "curtain", area="new"),
            entity("cover.b", "blind", area="new"),
            entity("cover.c", "shade", available=False),
            entity("cover.window", "window"),
            entity("cover.shutter", "shutter"),
            entity("cover.garage", "garage"),
            entity("cover.hidden", "curtain", hidden=True),
            entity("cover.group", "curtain", platform="group"),
            entity("binary_sensor.w", "window"),
            entity("binary_sensor.d", "door"),
            entity("binary_sensor.lid", "opening"),
            entity("binary_sensor.g", "garage_door"),
            entity("binary_sensor.motion", "motion"),
            entity("binary_sensor.off", "opening", disabled=True),
            entity("binary_sensor.diagnostic", "opening", category="diagnostic"),
            entity("sensor.vendor", "opening"),
        )
        found = discover_openings(Inventory(rows, (), ()))
        self.assertEqual({c.ref.entity_id for c in found},
                         {"cover.a","cover.b","cover.c","binary_sensor.w",
                          "binary_sensor.d","binary_sensor.lid","binary_sensor.g"})
        by_id = {c.ref.entity_id:c for c in found}
        self.assertFalse(by_id["cover.c"].available)
        self.assertIsNone(by_id["binary_sensor.lid"].suggested_purpose)
        self.assertEqual(by_id["binary_sensor.w"].suggested_purpose, OpeningPurpose.WINDOW)
        validate_unique(found)
        with self.assertRaises(ValueError):
            validate_unique((*found, found[0]))

    def test_stable_identity_and_exclusions(self):
        a = EntityRef("cover.before", "stable")
        b = EntityRef("cover.after", "stable")
        self.assertEqual(target_for(OpeningKind.CURTAIN,a), target_for(OpeningKind.CURTAIN,b))
        self.assertNotEqual(target_for(OpeningKind.CURTAIN,b),
                            target_for(OpeningKind.CURTAIN,EntityRef("cover.after","new")))
        self.assertEqual(discover_openings(Inventory((entity("cover.after","curtain",registry="stable"),),(),()), excluded=(a,)), ())

    def test_state_mapping_purpose_and_unknown(self):
        lid = ContactSemantics(OpeningPurpose.LID, "off", "on")
        self.assertEqual((lid.state("on"),lid.state("off")),("closed","open"))
        custom = ContactSemantics(OpeningPurpose.CUSTOM, "开着","关着","储物箱")
        self.assertEqual(custom.state("开着"),"open")
        for raw in ("unknown","unavailable",None,True,"异常"):
            self.assertEqual(custom.state(raw),"unknown")
        with self.assertRaises(ValueError):
            ContactSemantics(OpeningPurpose.CUSTOM)
        with self.assertRaises(ValueError):
            ContactSemantics(OpeningPurpose.WINDOW, "on","on")
        with self.assertRaises(ValueError):
            ContactSemantics(OpeningPurpose.DOOR, "unknown","off")

    def test_all_curtains_one_device_per_line(self):
        ids = {"home.access.curtains.curtains_all"}
        raw = "主卧窗帘：打开。次卧窗帘：关闭。客厅遮光帘：正在打开。儿童房窗帘：状态无法确认。"
        expected = "全屋窗帘状态\n\n主卧窗帘：已打开\n次卧窗帘：已关闭\n客厅遮光帘：正在打开\n儿童房窗帘：状态未知"
        self.assertEqual(polish_native_reply(raw, ids),expected)
        self.assertEqual(polish_native_reply(expected, ids),expected)
        self.assertEqual(polish_native_reply(raw, {"home.access.door.windows_all"}),raw)
        self.assertEqual(polish_native_reply("窗帘状态暂不可用。",ids),"窗帘状态暂不可用。")

    def test_grouped_positions_do_not_collapse_devices(self):
        ids = {"home.access.curtains.curtain_pos_master",
               "home.access.curtains.curtain_pos_secondary",
               "home.access.curtains.curtain_pos_living_dining"}
        raw = "门锁及窗帘 · 全屋窗帘\n\n" + "\n".join(
            n+"窗帘：打开，设备报告开合位置100%。" for n in ("主卧","次卧","客厅"))
        expected = "全屋窗帘状态\n\n主卧窗帘：已打开\n次卧窗帘：已打开\n客厅窗帘：已打开"
        self.assertEqual(polish_native_reply(raw,ids),expected)


    def test_status_position_contract(self):
        from nexora_menu_test.providers.home.access import curtain_status
        cases=(
            ("open",100,"已打开","已打开（100%）"),
            ("closed",0,"已关闭","已关闭（0%）"),
            ("open",65,"已打开（65%）","已打开（65%）"),
            ("opening",35,"正在打开（35%）","正在打开（35%）"),
            ("closing",20,"正在关闭（20%）","正在关闭（20%）"),
            ("open",None,"已打开","已打开（位置未知）"),
            ("unknown",100,"状态未知","状态未知"),
            ("open",0,"已打开（位置0%，状态与位置不一致）","已打开（位置0%，状态与位置不一致）"),
            ("closed",65,"已关闭（位置65%，状态与位置不一致）","已关闭（位置65%，状态与位置不一致）"),
        )
        for state,pos,status,explicit in cases:
            self.assertEqual(curtain_status(state,pos),status)
            self.assertEqual(curtain_status(state,pos,explicit_position=True),explicit)

    def test_snapshot_presentation_and_explicit_position(self):
        from nexora_menu_test.providers.home.access import curtain_presentation
        from nexora_menu_test.providers.home.readings import Readings
        from nexora_menu_test.providers.home.contract import Request
        from nexora_menu_test.core.bindings import EntityRef
        from nexora_menu_test.data_access.entity_reader import EntitySnapshot
        d={"curtains":{"主卧":"cover.a","次卧":"cover.b"}}
        r=Readings({"cover.a":EntitySnapshot(EntityRef("cover.a"),"open",{"current_position":100}),
                    "cover.b":EntitySnapshot(EntityRef("cover.b"),"closed",{"current_position":0})})
        cid="home.access.curtains.curtains_all"
        p={cid:curtain_presentation(Request("curtains","all"),d,r)}
        self.assertEqual(polish_native_reply("raw",{cid},presentation=p),
                         "全屋窗帘状态\n\n主卧窗帘：已打开\n次卧窗帘：已关闭")
        cid="home.access.curtains.curtain_pos_master"
        p={cid:curtain_presentation(Request("curtain_pos","主卧"),d,r)}
        self.assertEqual(polish_native_reply("raw",{cid},presentation=p),"主卧窗帘：已打开（100%）")
        self.assertEqual(polish_native_reply("门锁及窗帘 · 全屋窗帘\n\nraw",{cid},presentation=p),
                         "全屋窗帘状态\n\n主卧窗帘：已打开")
        cid="home.access.curtains.curtain_master"
        p={cid:curtain_presentation(Request("curtain","主卧"),d,r)}
        self.assertEqual(polish_native_reply("raw",{cid},presentation=p),"主卧窗帘：已打开")
