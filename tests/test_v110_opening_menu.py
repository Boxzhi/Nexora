"""Dynamic menu overlay and actual Agent path; no static catalog growth."""
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
from test_menu import BASE,SET,mod
from test_v100_independent import NOW
from test_v100_no_yaml_acceptance import load_independent
from test_v100_provider_profiles import snap,all_inventory,group
from test_v100_home_foundation import Reader
from test_v110_opening_provider import configured
from nexora_menu_test.discovery.openings import OpeningPurpose
from nexora_menu_test.discovery.provider_profiles import project,catalog
from nexora_menu_test.providers.home import contract as hc
from nexora_menu_test.providers.utilities import contract as uc
from nexora_menu_test.providers.utilities.history_sources import HistorySources
from nexora_menu_test.providers.utilities.history_audit import config_from_options
from nexora_menu_test.independent import IndependentRuntime
from nexora_menu_test.menu import opening_menu,OPENING_PARENT,OPENING_DEVICES
from nexora_menu_test.scene_layout import build_layout
from nexora_menu_test.core.bindings import BindingSnapshot

def menu_for():
    menu=mod.Menu([json.loads(f.read_text()) for f in sorted((BASE/"catalogs").glob("*.json"))],settings=SET)
    menu.install_scene_layout(build_layout(menu))
    return menu

def select(menu,key,item):
    return str(menu.sessions[key].shown.index(item)+1)

class OpeningMenuTests(unittest.IsolatedAsyncioTestCase):
    def test_paging_and_revision_guard(self):
        bs=tuple(configured("cover.c"+str(i),"窗帘"+str(i)) for i in range(23))
        p=project(snap(*bs),all_inventory(bs))
        menu=menu_for()
        count=len(menu.capabilities)
        overlay=opening_menu(p)
        token=menu.opening_overlay.set(overlay)
        try:
            self.assertTrue(menu._available(OPENING_PARENT,lambda _:False))
            out=menu._render("a",OPENING_PARENT,lambda _:False)
            self.assertIn("全屋窗帘",out.text)
            self.assertNotIn("窗户状态",out.text)
            menu.route("a",select(menu,"a",OPENING_DEVICES),lambda _:False)
            self.assertEqual(len(menu.sessions["a"].shown),20)
            self.assertIn("99. 下一页",menu._render("b",OPENING_DEVICES,lambda _:False).text)
            out=menu.route("a","99",lambda _:False)
            self.assertIn("98. 上一页",out.text)
            self.assertEqual(len(menu.sessions["a"].shown),3)
            chosen=menu.sessions["a"].shown[0]
            self.assertEqual(menu.route("a","1",lambda _:False).opening,overlay.requests[chosen])
            self.assertEqual(len(menu.capabilities),count)
            p2=project(BindingSnapshot(2,bs[1:]),all_inventory(bs))
            menu.opening_overlay.set(opening_menu(p2))
            self.assertIn("配置已更新",menu.route("a","1",lambda _:False).text)
        finally:
            menu.opening_overlay.reset(token)
        self.assertFalse(menu._available(OPENING_DEVICES,lambda _:False))

    async def test_actual_agent_numeric_and_existing_curtain_scene(self):
        old=group("home.curtain.主卧",{"cover":["cover.old"]},name="主卧窗帘")
        a=configured("cover.a","儿童房窗帘")
        w=configured("binary_sensor.w","厨房窗户",OpeningPurpose.WINDOW)
        d=configured("binary_sensor.d","房门",OpeningPurpose.DOOR)
        l=configured("binary_sensor.l","柜门",OpeningPurpose.CABINET)
        bs=(old,a,w,d,l)
        storage=NS(snapshot=snap(*bs))
        inventory=all_inventory(bs)
        async def profiles(**kw):
            return project(storage.snapshot,inventory,**kw)
        editor=NS(storage=storage,async_profiles=profiles)
        config=config_from_options({})
        runtime=IndependentRuntime(editor,SET,{},HistorySources(config,None,None,clock=lambda:NOW),
                                   catalog(),uc.registry(),hc.registry())
        reader=Reader()
        reader.values={"cover.old":("closed",{"current_position":0}),
                       "cover.a":("open",{"current_position":65}),
                       "binary_sensor.w":("off",{}),"binary_sensor.d":("on",{}),
                       "binary_sensor.l":("off",{})}
        _,conv,it,module=load_independent()
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        menu=Menu([json.loads(f.read_text()) for f in sorted((BASE/"catalogs").glob("*.json"))],settings=SET)
        menu.install_scene_layout(layout.build_layout(menu))
        conv.async_converse=AsyncMock(side_effect=AssertionError("unexpected delegation"))
        agent=module.IndependentAgent(NS(),"entry",menu,"fallback",runtime,
                                        reader_factory=lambda _:reader,clock=lambda:NOW)
        async def ask(text,cid="opening"):
            u=NS(text=text,conversation_id=cid,context=NS(user_id=None),device_id=None,
                 satellite_id=None,language="zh-CN",extra_system_prompt=None)
            out=(await agent.async_process(u)).response
            return out.speech,out.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
        key=(None,None,None,"opening")
        await ask("help")
        await ask(select(menu,key,"scene.home"))
        out,_=await ask(select(menu,key,OPENING_PARENT))
        self.assertIn("房门状态",out)
        self.assertIn("其他开合设备",out)
        self.assertIn("单个设备查询",out)
        out,trace=await ask(select(menu,key,OPENING_PARENT+".curtains"))
        expected="全屋窗帘状态\n\n主卧窗帘：已关闭\n儿童房窗帘：已打开（65%）"
        self.assertEqual(out,expected)
        self.assertEqual(trace["route"],"native")
        self.assertEqual(trace["capabilities"],[{"id":"home.access.curtains.curtains_all","status":"completed"}])
        phrase=next(q for q,sid in menu.scene_language.exact.items() if sid==OPENING_PARENT+".curtains")
        self.assertEqual((await ask(phrase,"natural"))[0],expected)
        out,trace=await ask(select(menu,key,OPENING_PARENT+".windows"))
        self.assertEqual(out,"已监测窗户状态\n\n厨房窗户：已关闭")
        self.assertEqual([e.entity_id for e in reader.calls[-1][0]],["binary_sensor.w"])
        out,trace=await ask(select(menu,key,OPENING_PARENT+".dynamic_doors"))
        self.assertEqual(out,"已监测房门状态\n\n房门：已打开")
        out,trace=await ask(select(menu,key,OPENING_PARENT+".dynamic_other"))
        self.assertEqual(out,"其他开合设备\n\n柜门：已关闭")
        await ask(select(menu,key,OPENING_DEVICES))
        selected=next(i for i in menu.sessions[key].shown if i.endswith(a.target.id.rsplit(":",1)[-1]))
        out,trace=await ask(select(menu,key,selected))
        self.assertEqual(out,"儿童房窗帘：已打开（65%）")
        self.assertEqual(trace["capabilities"],[{"id":"home.opening.state","status":"completed"}])
        self.assertEqual([e.entity_id for e in reader.calls[-1][0]],["cover.a"])
        for text,expected,cap in (
            ("儿童房窗帘状态","儿童房窗帘：已打开（65%）","home.opening.state"),
            ("儿童房窗帘开合百分比","儿童房窗帘：已打开（65%）","home.opening.position"),
            ("厨房窗户关了吗","厨房窗户：已关闭","home.opening.state"),
            ("房门状态","已监测房门状态\n\n房门：已打开","home.opening.doors"),
            ("柜门关了吗","柜门：已关闭","home.opening.state"),
            ("哪些窗户没关","未关闭的已监测窗户\n\n均已关闭","home.opening.windows_open"),
        ):
            out,trace=await ask(text,"language")
            self.assertEqual(out,expected,text)
            self.assertEqual(trace["capabilities"],[{"id":cap,"status":"completed"}],text)
        prefix="全屋状态 · 门锁及开合设备 · "
        for tail,expected,cap in (
            ("全屋窗帘","全屋窗帘状态\n\n主卧窗帘：已关闭\n儿童房窗帘：已打开（65%）","home.access.curtains.curtains_all"),
            ("窗户状态","已监测窗户状态\n\n厨房窗户：已关闭","home.access.door.windows_all"),
            ("房门状态","已监测房门状态\n\n房门：已打开","home.opening.doors"),
            ("其他开合设备","其他开合设备\n\n柜门：已关闭","home.opening.other"),
            ("单个设备查询 · 儿童房窗帘","儿童房窗帘：已打开（65%）","home.opening.state"),
        ):
            out,trace=await ask(prefix+tail,"scoped")
            self.assertEqual(out,expected,tail)
            self.assertEqual(trace["route"],"native",tail)
            self.assertEqual(trace["capabilities"],[{"id":cap,"status":"completed"}],tail)
        self.assertEqual(menu.scene_language.match(prefix+"入户门状态"),"scene.home.access.door")
        for invalid in ("单个设备查询 · 不存在的设备","单个设备查询 · 儿童房窗帘，然后关闭柜门"):
            before=len(reader.calls)
            out,trace=await ask(prefix+invalid,"scoped-guard")
            self.assertEqual(trace["route"],"guard",invalid)
            self.assertEqual(len(reader.calls),before,invalid)
        reader.values["cover.a"]=("open",{"current_position":100})
        self.assertEqual((await ask("儿童房窗帘状态","follow"))[0],"儿童房窗帘：已打开")
        self.assertEqual((await ask("百分比呢","follow"))[0],"儿童房窗帘：已打开（100%）")
        for text in ("关闭柜门","把柜门关上","关柜门","儿童房窗帘状态，然后关闭柜门"):
            before=len(reader.calls)
            out,trace=await ask(text,"guard")
            self.assertEqual(trace["route"],"guard",text)
            self.assertEqual(len(reader.calls),before,text)
        storage.snapshot=BindingSnapshot(2,(old,w,d,l))
        before=len(reader.calls)
        out,trace=await ask("1")
        self.assertIn("配置已更新",out)
        self.assertEqual(len(reader.calls),before)
        self.assertEqual(trace["route"],"local_reply")
        conv.async_converse.assert_not_awaited()
        self.assertEqual(len(menu.capabilities),443)
        await agent.async_close()

    def test_migrated_lid_only_dynamic_menu_preserves_legacy_scene(self):
        from test_v110_opening_storage import legacy
        from nexora_menu_test.discovery.openings import plan_opening_migration
        before=legacy()
        p=project(plan_opening_migration(before),all_inventory(before.bindings),dynamic_openings=True)
        menu=menu_for()
        token=menu.opening_overlay.set(opening_menu(p))
        try:
            self.assertNotIn("scene.home.devices.lid",{x.id for x in menu._children("scene.home.devices")})
            self.assertTrue(menu._available("scene.home.devices.lid",lambda _:True))
            self.assertIn("scene.home.devices.heater",{x.id for x in menu._children("scene.home.devices")})
            self.assertIn("其他开合设备",menu._render("a",OPENING_PARENT,lambda _:True).text)
        finally:
            menu.opening_overlay.reset(token)
        self.assertIn("scene.home.devices.lid",{x.id for x in menu._children("scene.home.devices")})
