import unittest
from dataclasses import replace
from types import SimpleNamespace as NS
from test_v100_discovery_scanner import ent,dev,state
from nexora_menu_test.discovery.scanner import scan
from nexora_menu_test.discovery.classifier import classify_inventory
from nexora_menu_test.discovery.capabilities import (generate_lights,generate_role_capabilities,
    Availability,MetricRule)
from nexora_menu_test.core.bindings import BindingSnapshot,BindingDisposition
from nexora_menu_test.core.targets import TargetKind,TargetRef

def profile(n=15,area_count=10):
    areas=tuple(NS(id=f"a{i}",name=f"Area {i}") for i in range(area_count))
    entities=tuple(ent(f"light.fixture_{i}",area_id=f"a{i%area_count}",
        capabilities={"supported_color_modes":["onoff"] if i<9 else ["brightness"] if i<12 else ["color_temp"]})
        for i in range(n))
    return scan(entities,(dev(),),areas,tuple(state(e.entity_id) for e in entities))

def catalog(inventory):
    return generate_lights(BindingSnapshot(1,classify_inventory(inventory)),inventory)

class DynamicTests(unittest.TestCase):
    def test_reference_profile(self):
        c=catalog(profile())
        self.assertEqual(len(c.entries),144)
        self.assertEqual(sum(e.visible for e in c.entries),123)
        self.assertEqual(sum(e.availability==Availability.UNSUPPORTED for e in c.entries),21)
        self.assertEqual(len(c.light_scopes),11)
        home=next(s for s in c.light_scopes if s.target.kind==TargetKind.HOME)
        self.assertEqual(len(home.members),15)
        self.assertEqual(len(c.registry(1).capabilities),144)
        print("V100_DYNAMIC_LIGHTS=144; visible=123; unsupported=21; scopes=11")

    def test_dynamic_profile_and_no_empty_home(self):
        c=catalog(profile(31,4))
        self.assertEqual(len(c.entries),31*3+5*9)
        self.assertEqual(len(c.light_scopes),5)
        self.assertEqual(catalog(profile(0,4)).entries,())

    def test_unknown_modes_visible_and_offline_preserved(self):
        i=scan((ent("light.test"),),(dev(),),(NS(id="a",name="Area"),),(state(),))
        c=catalog(i)
        fixture=[e for e in c.entries if e.spec.target.kind==TargetKind.FIXTURE]
        self.assertEqual([e.availability for e in fixture],[Availability.READY,Availability.UNKNOWN,Availability.UNKNOWN])
        offline=scan((ent("light.test"),),(dev(),),(NS(id="a",name="Area"),),())
        self.assertEqual(len(catalog(offline).entries),len(c.entries))
        self.assertTrue(all(e.visible for e in catalog(offline).entries))

    def test_candidates_and_exclusions_do_not_generate(self):
        i=profile(1,1)
        b=classify_inventory(i)[0]
        for disposition in (BindingDisposition.CANDIDATE,BindingDisposition.EXCLUDED):
            s=BindingSnapshot(1,(replace(b,disposition=disposition,
                roles=() if disposition==BindingDisposition.EXCLUDED else b.roles),))
            self.assertEqual(generate_lights(s,i).entries,())

    def test_rename_retains_capability_ids(self):
        i=profile(1,1)
        before=catalog(i)
        after=scan((ent("light.renamed",id="reg-light.fixture_0",area_id="a0",
                         capabilities={"supported_color_modes":["onoff"]}),),
                   (dev(),),(NS(id="a0",name="Renamed area"),),())
        self.assertEqual({e.spec.id for e in before.entries},{e.spec.id for e in catalog(after).entries})

    def test_duplicate_source_refused(self):
        i=profile(1,1)
        b=classify_inventory(i)[0]
        other=replace(b,target=TargetRef(TargetKind.FIXTURE,"other"))
        with self.assertRaises(ValueError):
            generate_lights(BindingSnapshot(1,(b,other)),i)

    def test_role_rules_require_exact_adapter_and_roles(self):
        i=scan((ent("climate.test"),),(dev(),),(NS(id="a",name="Area"),),())
        s=BindingSnapshot(1,classify_inventory(i))
        rule=MetricRule("native.climate","appliance","climate",("ha.climate",),"status","status",("climate",))
        missing=replace(rule,metric="extra",required_roles=("missing",))
        wrong=replace(rule,adapter_ids=("other",),metric="other")
        c=generate_role_capabilities(s,i,(rule,missing,wrong))
        self.assertEqual(len(c.entries),2)
        self.assertEqual([e.availability for e in c.entries],[Availability.TEMPORARY,Availability.NOT_CONFIGURED])
        self.assertEqual(len(generate_role_capabilities(s,i,()).entries),0)
        with self.assertRaises(ValueError):
            generate_role_capabilities(s,i,(rule,rule))
