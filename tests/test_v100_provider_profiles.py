"""Real provider projections, exact catalog coverage and partial installation."""
import unittest
from dataclasses import replace
from datetime import datetime,timezone
from pathlib import Path
import json
from unittest.mock import patch
from test_v100_discovery_scanner import ent,state
from test_v100_provider_roles import inventory
from test_v100_home_foundation import Reader,fixture
from test_v100_utility_parity import SOURCE
from nexora_menu_test.core.bindings import BindingSnapshot,BindingDisposition,BindingOrigin,EntityRef
from nexora_menu_test.discovery import provider_roles as roles
from nexora_menu_test.discovery import provider_role_templates as reference_roles
from nexora_menu_test.discovery import provider_profiles as p
from nexora_menu_test.providers.home import provider as home
from nexora_menu_test.providers.home.contract import Request as HomeRequest
from nexora_menu_test.providers.utilities import provider as util
from nexora_menu_test.providers.utilities.contract import Request as UtilityRequest
from nexora_menu_test.providers.appliances.provider import ApplianceProvider
from nexora_menu_test.scene_layout import build_layout
from test_menu import mod,SET,BASE

C=p.catalog()

def group(cid,raw,options=(),name=None,disposition=BindingDisposition.ACTIVE):
    b=roles.proposal(cid,{k:tuple(EntityRef(e,"reg-"+e) for e in ids) for k,ids in raw.items()},
        BindingOrigin.CONFIRMED,name=name,options=options)
    return replace(b,disposition=disposition)

def snap(*bs):
    return BindingSnapshot(1,bs)

def query(profiles,cid):
    return p.assess(profiles,C[cid])

def all_inventory(bs):
    refs={e for b in bs for r in b.roles for e in r.entities}
    return inventory(*(ent(e.entity_id,id=e.registry_id) for e in refs),
        states=tuple(state(e.entity_id,"off",supported_color_modes=["color_temp"]) for e in refs))

class ProfilesTests(unittest.IsolatedAsyncioTestCase):
    def test_empty_and_candidates_never_enable_any_registered_capability(self):
        i=inventory(ent("light.a",name="客厅吸顶灯",area_id="living"))
        candidate=roles.discover_provider_roles(i).proposals[0]
        x=p.project(snap(candidate),i)
        v=p.availability(x,C)
        self.assertEqual(len(v),443)
        self.assertTrue(all(a.status=="hidden" and not a.readable for a in v.values()))
        self.assertIsNone(x.lights)
        self.assertFalse(x.home.refs)
        self.assertFalse(x.utilities.refs)

    def test_light_online_offline_modes_identity_and_exclusion(self):
        cid="lights.fixtures.living_ceiling."
        b=group("lights.living_ceiling",{"light":["light.a"]})
        i=inventory(ent("light.a"),states=(state("light.a","on",supported_color_modes=["onoff"]),))
        x=p.project(snap(b),i)
        self.assertEqual(query(x,cid+"single_state").status,"visible")
        self.assertEqual(query(x,cid+"brightness").status,"hidden")
        i=inventory(ent("light.renamed",id="reg-light.a"),ent("light.a",id="new"))
        y=p.project(snap(b),i,previous=x)
        self.assertEqual(y.light_targets["lights.fixtures.living_ceiling"],"light.renamed")
        self.assertEqual(query(y,cid+"single_state").status,"temporary")
        self.assertEqual(query(y,cid+"brightness").status,"hidden")
        self.assertEqual(y.lights.bindings.bindings[0].roles[0].entities[0].registry_id,"reg-light.a")
        z=p.project(snap(b),inventory(ent("light.a",id="new")))
        self.assertEqual(query(z,cid+"single_state").status,"temporary")
        self.assertFalse(query(z,cid+"single_state").readable)
        self.assertIsNone(z.lights)
        z=p.project(snap(b),inventory(ent("light.a",disabled_by="user")))
        self.assertEqual(query(z,cid+"single_state").status,"hidden")
        z=p.project(snap(replace(b,roles=(),disposition=BindingDisposition.EXCLUDED)),i)
        self.assertEqual(query(z,cid+"single_state").status,"hidden")

    async def test_partial_home_no_fake_entities_or_fixed_light_count(self):
        b=group("home.light.living_ceiling",{"light":["light.a"]})
        t=group("home.environment.主卧",{"temp":["sensor.temp"]})
        x=p.project(snap(b,t),all_inventory((b,t)))
        reader=Reader()
        reader.values={"light.a":("off",{}),"sensor.temp":("20.5",{})}
        out=await home.evaluate(HomeRequest("lights","all"),x.home,reader)
        self.assertEqual(out.speech,"可读取的1组已绑定灯光均已关闭。")
        out=await home.evaluate(HomeRequest("overview","all"),x.home,reader)
        self.assertIn("20.5℃",out.speech)
        self.assertIn("状态无法确认",out.speech)
        self.assertNotIn("15组",out.speech)
        self.assertTrue(all(e.entity_id in reader.values for refs,_ in reader.calls for e in refs))
        with self.assertRaises(TypeError):
            x.home.data["climate"]["主卧"]["temp"]="sensor.other"

    async def test_partial_utility_and_public_metric_parity(self):
        legacy=reference_roles.utility_extract(SOURCE)
        for actual,original in ((p.ELECTRIC,legacy.electric),(p.GAS,legacy.gas)):
            self.assertEqual(set(actual),set(original))
            for k in actual:
                self.assertEqual(actual[k][0:1]+actual[k][2:],original[k][0:1]+original[k][2:])
        b=group("utility.e.j",{"balance":["sensor.balance"]},name="测试住所")
        x=p.project(snap(b),all_inventory((b,)))
        self.assertEqual(query(x,"utility.electric.j.basic.balance").status,"visible")
        self.assertEqual(query(x,"utility.electric.l.basic.balance").status,"hidden")
        reader=Reader()
        reader.values["sensor.balance"]=("0",{})
        out=await util.evaluate(UtilityRequest("e","balance","j"),x.utilities,reader,datetime(2026,12,1,tzinfo=timezone.utc))
        self.assertIn("测试住所电费余额：0.00元",out.speech)
        self.assertEqual(set(x.utilities.refs),{"e.j.balance"})
        out=await util.evaluate(UtilityRequest("all","balances","j","all"),x.utilities,reader,datetime(2026,12,1,tzinfo=timezone.utc))
        self.assertIn("数据不可用",out.speech)

    async def test_partial_appliance_actual_binding_and_dependencies(self):
        b=group("appliance.w",{"power":["switch.power"]})
        x=p.project(snap(b),all_inventory((b,)))
        self.assertEqual(query(x,"appliance.washer.power").status,"visible")
        self.assertEqual(query(x,"appliance.washer.program").status,"hidden")
        self.assertEqual(query(x,"appliance.washer.status").status,"visible")
        self.assertIsNotNone(ApplianceProvider().binding(x.appliances,"w"))
        self.assertEqual(ApplianceProvider().binding(x.appliances,"w").roles[0].entities[0].registry_id,"reg-switch.power")

    def test_duration_capability_uses_sensor_kind_and_binding(self):
        for kind,status in (("es3","visible"),("es5","hidden")):
            b=group("home.presence.玄关",{"presence":["sensor.motion"],"present":["sensor.duration"]},options=(("sensor_kind",kind),))
            x=p.project(snap(b),all_inventory((b,)))
            cap=next(c for c in C.values() if c["intent"]=="LuxeHomeQuery" and c["slots"]["luxe_home_query"]=="duration_present" and c["slots"]["luxe_home_target"]=="玄关")
            self.assertEqual(p.assess(x,cap).status,status)

    def test_full_catalog_assessment_and_scene_filter(self):
        bs=[]
        for i,(cid,g) in enumerate(roles.GROUPS.items()):
            if cid=="home.family.爷爷":continue
            opt=()
            if cid.startswith("home.presence."):
                opt=(("sensor_kind","es3"),)
            elif cid=="home.utility":
                opt=(("e1_label","账户一电费"),("e2_label","账户二电费"))
            raw={r:[domain.split("|")[0]+f".test_{i}_{j}"] for j,(r,domain) in enumerate(g.domains)}
            bs.append(group(cid,raw,opt))
        x=p.project(snap(*bs),all_inventory(bs))
        v=p.availability(x,C)
        self.assertEqual(len(v),443)
        self.assertEqual(sum(a.status=="hidden" for a in v.values()),2)
        cats=[json.loads(f.read_text()) for f in sorted((BASE/"catalogs").glob("*.json"))]
        m=mod.Menu(cats,settings=SET)
        m.install_scene_layout(build_layout(m))
        visible=lambda c:v[c["id"]].status!="hidden"
        self.assertEqual(len(m.scenes),150)
        self.assertEqual(sum(m._available(cid,visible) for cid in m.scenes),149)
        self.assertTrue(all(a.readable for a in v.values() if a.status!="hidden"))

    def test_partial_menu_empty_roots_and_coverage_note(self):
        b=group("lights.living_ceiling",{"light":["light.a"]})
        x=p.project(snap(b),all_inventory((b,)))
        cats=[json.loads(f.read_text()) for f in sorted((BASE/"catalogs").glob("*.json"))]
        m=mod.Menu(cats,settings=SET)
        m.install_scene_layout(build_layout(m))
        v=p.availability(x,C)
        r=m.route("one","help",available=lambda c:v[c["id"]].status!="hidden")
        self.assertIn("灯光",r.text)
        self.assertNotIn("水电气",r.text)
        self.assertNotIn("家电",r.text)
        self.assertNotIn("全屋状态",r.text)
        self.assertIn("未配置",p.coverage_note(query(x,"lights.all.total")))

    async def test_editor_projection_refresh_without_writes(self):
        from test_v100_binding_storage import Backend
        from nexora_menu_test.discovery.provider_editor import ProviderEditor,manual_proposal
        from nexora_menu_test.discovery.storage import BindingStorage
        backend=Backend()
        inv=[inventory(ent("light.a",name="客厅吸顶灯",area_id="living"),
                       states=(state("light.a","on",supported_color_modes=["onoff"]),))]
        async def sources(i):
            return roles.discover_provider_roles(i)
        editor=ProviderEditor(BindingStorage(backend),lambda:inv[0],sources)
        cid="lights.fixtures.living_ceiling.single_state"
        self.assertEqual(query(await editor.async_profiles(),cid).status,"hidden")
        view=await editor.async_open()
        await editor.async_save(view,manual_proposal(view,"lights.living_ceiling",{"light":["light.a"]}))
        self.assertEqual(query(await editor.async_profiles(),cid).status,"visible")
        inv[0]=inventory(ent("light.a"))
        self.assertEqual(query(await editor.async_profiles(),cid).status,"temporary")
        self.assertEqual(query(await editor.async_profiles(),"lights.fixtures.living_ceiling.brightness").status,"hidden")
        self.assertEqual(backend.writes,1)
        await editor.async_exclude(await editor.async_open(),"lights.living_ceiling")
        self.assertEqual(query(await editor.async_profiles(),cid).status,"hidden")
        self.assertEqual(backend.writes,2)

    async def test_full_home_projection_preserves_all_original_replies(self):
        from home_profiles import profile
        from nexora_menu_test.providers.home.bindings import build
        from nexora_menu_test.providers.home.contract import registry
        d=fixture()
        with patch.object(reference_roles,"extract",return_value=d):
            proposals=reference_roles.discover_provider_roles(inventory(),legacy_sources={"LuxeHomeQuery":"fixture"}).proposals
        bs=tuple(replace(b,origin=BindingOrigin.CONFIRMED,disposition=BindingDisposition.ACTIVE) for b in proposals if b.roles)
        # Build a registry for each original reference without changing the
        # state-only identity if the source was originally unregistered.
        refs={e for b in bs for r in b.roles for e in r.entities}
        i=inventory(states=tuple(state(e.entity_id) for e in refs))
        projected=p.project(snap(*bs),i)
        reader=Reader()
        original=build(d,reader)
        for mode in ("normal","all_on","missing"):
            reader.values=profile(d,mode)
            for c in registry().values():
                slots=c["slots"]
                req=HomeRequest(slots["luxe_home_query"],slots["luxe_home_target"])
                expected=await home.evaluate(req,original,reader)
                actual=await home.evaluate(req,projected.home,reader)
                expected_speech=expected.speech
                if req.query=="lid":
                    # RC.5 deliberately standardizes the standalone wording
                    # with the overview; the legacy reference has no event role.
                    expected_speech={
                        "马桶盖：打开。":"马桶盖：已打开",
                        "马桶盖：关闭。":"马桶盖：已合上",
                        "马桶盖：状态无法确认。":"马桶盖：状态未知",
                    }[expected_speech]
                if req.query=="windows":
                    # v1.1.0 windows are independent of entry-door locks.
                    expected_speech="未配置窗户开合传感器"
                    self.assertEqual(reader.calls[-1][0],())
                self.assertEqual(actual.speech,expected_speech,(mode,c["id"]))

    async def test_full_utility_projection_preserves_all_original_replies(self):
        from test_v100_utility_parity import Reader as UReader,profile,NOW,slots_for
        from types import SimpleNamespace
        from nexora_menu_test.providers.utilities.contract import registry,request_for
        original=reference_roles.utility_extract(SOURCE)
        proposals=reference_roles.discover_provider_roles(inventory(),legacy_sources={"LuxeUtilityQuery":SOURCE}).proposals
        bs=tuple(replace(b,origin=BindingOrigin.CONFIRMED,disposition=BindingDisposition.ACTIVE) for b in proposals)
        refs={e for b in bs for r in b.roles for e in r.entities}
        projected=p.project(snap(*bs),inventory(states=tuple(state(e.entity_id) for e in refs)))
        reader=UReader()
        contracts=registry()
        for mode in ("normal","missing","stale"):
            profile(reader,original,NOW,mode)
            for c in contracts.values():
                reply=SimpleNamespace(capability=c["id"],slots=slots_for(c,NOW))
                req=request_for(c,reply,contracts,NOW.date())
                expected=await util.evaluate(req,original,reader,NOW)
                actual=await util.evaluate(req,projected.utilities,reader,NOW)
                self.assertEqual(actual.speech,expected.speech,(mode,c["id"]))
