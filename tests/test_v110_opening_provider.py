"""Real projected bindings, identity-selected reads and dynamic native targets."""
import unittest
from dataclasses import replace
from test_v100_provider_profiles import all_inventory,group,snap,query
from test_v100_provider_roles import inventory
from test_v100_discovery_scanner import ent,state
from test_v100_home_foundation import Reader
from nexora_menu_test.core.bindings import EntityRef,BindingDisposition
from nexora_menu_test.discovery.openings import (
    OpeningCandidate,OpeningKind,OpeningPurpose,ContactSemantics,
    opening_binding,plan_opening_migration,
)
from nexora_menu_test.discovery.provider_profiles import project
from nexora_menu_test.providers.home.contract import Request
from nexora_menu_test.providers.home.provider import evaluate
from nexora_menu_test.reply_format import polish_native_reply

def configured(eid,name,purpose=None,*,open_value="on",closed_value="off"):
    kind=OpeningKind.CURTAIN if purpose is None else OpeningKind.CONTACT
    c=OpeningCandidate(kind,EntityRef(eid,"reg-"+eid),name,None,None,True)
    semantics=ContactSemantics(purpose,open_value,closed_value) if purpose else None
    return opening_binding(c,semantics=semantics)

class OpeningProvider(unittest.IsolatedAsyncioTestCase):
    async def test_windows_only_reads_confirmed_window_contacts(self):
        w=configured("binary_sensor.w","主卧窗户",OpeningPurpose.WINDOW)
        door=configured("binary_sensor.d","房门",OpeningPurpose.DOOR)
        lid=configured("sensor.lid","马桶盖",OpeningPurpose.LID,open_value="关着",closed_value="开着")
        lock=group("home.lock",{"lock":["sensor.lock"]})
        bs=(w,door,lid,lock)
        p=project(snap(*bs),all_inventory(bs))
        r=Reader()
        r.values={"binary_sensor.w":("on",{}),"binary_sensor.d":("off",{}),"sensor.lid":("开着",{})}
        self.assertEqual(query(p,"home.access.door.windows_all").status,"visible")
        out=await evaluate(Request("windows","all"),p.home,r)
        self.assertEqual(out.speech,"已监测窗户状态\n\n主卧窗户：已打开")
        self.assertEqual([e.entity_id for e in r.calls[-1][0]],["binary_sensor.w"])
        self.assertEqual((await evaluate(Request("opening_doors","all"),p.home,r)).speech,"已监测房门状态\n\n房门：已关闭")
        self.assertEqual((await evaluate(Request("opening_state",lid.target.id),p.home,r)).speech,"马桶盖：已合上")
        before=len(r.calls)
        for req in (Request("opening_state","sensor.lock"),Request("opening_position",lid.target.id),Request("windows","other")):
            with self.assertRaises(ValueError):
                await evaluate(req,p.home,r)
        self.assertEqual(len(r.calls),before)

    async def test_dynamic_curtains_aggregate_position_and_legacy_deduplication(self):
        old=group("home.curtain.主卧",{"cover":["cover.old"]},name="主卧窗帘")
        a=configured("cover.a","儿童房东窗帘")
        b=configured("cover.b","儿童房西窗帘")
        bs=(old,a,b)
        p=project(snap(*bs),all_inventory(bs))
        r=Reader()
        r.values={"cover.old":("closed",{"current_position":0}),
                  "cover.a":("open",{"current_position":100}),
                  "cover.b":("open",{"current_position":65})}
        cid="home.access.curtains.curtains_all"
        out=await evaluate(Request("curtains","all"),p.home,r)
        expected="全屋窗帘状态\n\n主卧窗帘：已关闭\n儿童房东窗帘：已打开\n儿童房西窗帘：已打开（65%）"
        self.assertEqual(out.speech,expected)
        self.assertEqual(polish_native_reply(out.speech,{cid},presentation={cid:out.presentation}),expected)
        self.assertEqual(set(e.entity_id for e in r.calls[-1][0]),{"cover.old","cover.a","cover.b"})
        self.assertEqual((await evaluate(Request("opening_position",a.target.id),p.home,r)).speech,"儿童房东窗帘：已打开（100%）")
        migrated=project(plan_opening_migration(snap(*bs)),all_inventory(bs))
        out=await evaluate(Request("curtains","all"),migrated.home,r)
        self.assertEqual(out.speech,expected)
        self.assertEqual(query(migrated,"home.access.curtains.curtain_master").status,"visible")

    async def test_missing_and_excluded_are_not_read(self):
        a=configured("binary_sensor.a","窗户A",OpeningPurpose.WINDOW)
        b=configured("binary_sensor.b","窗户B",OpeningPurpose.WINDOW)
        c=configured("binary_sensor.c","窗户C",OpeningPurpose.WINDOW)
        c=replace(c,roles=(),disposition=BindingDisposition.EXCLUDED,excluded_refs=(c.roles[0].entities[0],))
        i=inventory(ent("binary_sensor.a",id="recycled"),ent("binary_sensor.renamed",id="reg-binary_sensor.b"),
                    ent("binary_sensor.c"),states=(state("binary_sensor.renamed","off"),))
        p=project(snap(a,b,c),i)
        r=Reader()
        r.values={"binary_sensor.a":("on",{}),"binary_sensor.renamed":("off",{})}
        out=await evaluate(Request("windows","all"),p.home,r)
        self.assertEqual(out.speech,"已监测窗户状态\n\n窗户A：状态未知\n窗户B：已关闭")
        self.assertEqual([e.entity_id for e in r.calls[-1][0]],["binary_sensor.renamed"])
        missing=project(snap(a),inventory())
        self.assertTrue(query(missing,"home.access.door.windows_all").readable)
        out=await evaluate(Request("windows","all"),missing.home,r)
        self.assertEqual(out.speech,"已监测窗户状态\n\n窗户A：状态未知")
        self.assertEqual(r.calls[-1][0],())

    async def test_no_window_binding_does_not_read_lock(self):
        lock=group("home.lock",{"lock":["sensor.lock"]})
        p=project(snap(lock),all_inventory((lock,)))
        self.assertEqual(query(p,"home.access.door.windows_all").status,"hidden")
        r=Reader()
        out=await evaluate(Request("windows","all"),p.home,r)
        self.assertEqual(out.speech,"未配置窗户开合传感器")
        self.assertEqual(r.calls[-1][0],())
