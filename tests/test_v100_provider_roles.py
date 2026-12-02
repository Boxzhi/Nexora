import unittest
from unittest.mock import patch
from test_v100_discovery_scanner import ent,dev,state
from test_v100_home_foundation import fixture
from types import SimpleNamespace as NS
from nexora_menu_test.discovery.scanner import scan
from nexora_menu_test.discovery import provider_roles as p
from nexora_menu_test.discovery import provider_role_templates as legacy
from nexora_menu_test.discovery.resolver import ResolutionStatus
from nexora_menu_test.discovery.adapters import AdapterRule,RoleRule,discover_adapters
from nexora_menu_test.core.bindings import BindingDisposition,BindingOrigin,EntityRef

AREAS=(NS(id="living",name="客厅"),NS(id="master",name="主卧"),NS(id="bath",name="卫生间"))

def inventory(*entities,devices=(),states=()):
    return scan(entities,devices,AREAS,states)
def candidates(view,cid):
    return [b for b in view.proposals if b.target.id=="native:"+cid]

class ProviderRolesTests(unittest.TestCase):
    def test_empty_and_schema(self):
        view=p.discover_provider_roles(inventory())
        self.assertEqual(set(view.empty),set(p.GROUPS))
        self.assertFalse(view.proposals)
        self.assertEqual(len([k for k in p.GROUPS if k.startswith("lights.")]),15)
        self.assertEqual(len([k for k in p.GROUPS if k.startswith("appliance.")]),7)
        self.assertEqual(len([k for k in p.GROUPS if k.startswith("utility.")]),4)
        self.assertIn("history",dict(p.GROUPS["utility.e.j"].domains))
        self.assertIn("present",dict(p.GROUPS["home.presence.玄关"].domains))
        self.assertNotIn("home.windows",p.GROUPS)
    def test_exact_light_and_ambiguity(self):
        i=inventory(ent("light.good",name="客厅吸顶灯",area_id="living"),
            ent("light.wrong_area",name="客厅吸顶灯",area_id="master"),
            ent("light.group",name="客厅吸顶灯",area_id="living",platform="group"),
            ent("light.hidden",name="客厅吸顶灯",area_id="living",hidden_by="user"),
            ent("switch.fake",name="客厅吸顶灯",area_id="living"),
            ent("light.similar",name="客厅吸顶灯备用",area_id="living"))
        b=candidates(p.discover_provider_roles(i),"lights.living_ceiling")
        self.assertEqual(len(b),1)
        self.assertEqual(b[0].roles[0].entities[0].entity_id,"light.good")
        self.assertEqual(b[0].disposition,BindingDisposition.CANDIDATE)
        self.assertFalse(b[0].entities_for("light"))
        i=inventory(ent("light.a",name="客厅吸顶灯",area_id="living"),
                    ent("light.b",name="客厅吸顶灯",area_id="living"),states=(state("light.a"),))
        view=p.discover_provider_roles(i)
        self.assertEqual(len(candidates(view,"lights.living_ceiling")),2)
        self.assertIn("lights.living_ceiling",view.ambiguous)
    def test_environment_same_device_and_units(self):
        d=dev(id="d",area_id="master")
        for unit,count in (("°C",1),("°F",0)):
            i=inventory(ent("sensor.t",device_id="d",device_class="temperature",unit_of_measurement=unit),
                ent("sensor.h",device_id="d",device_class="humidity",unit_of_measurement="%"),devices=(d,))
            self.assertEqual(len(candidates(p.discover_provider_roles(i),"home.environment.主卧")),count)
    def test_verified_adapter_route(self):
        i=inventory(ent("switch.w",translation_key="power"),ent("sensor.w",translation_key="phase"),
            devices=(dev(manufacturer="Synthetic",model_id="model"),))
        rule=AdapterRule("test.washer","washer","Synthetic","model","test",
                        (RoleRule("power","switch","power"),RoleRule("phase","sensor","phase")))
        adapters,issues=discover_adapters(i,(rule,))
        self.assertFalse(issues)
        self.assertFalse(candidates(p.discover_provider_roles(i),"appliance.w"))
        view=p.discover_provider_roles(i,adapters=adapters,adapter_targets=(("test.washer","appliance.w"),))
        b=candidates(view,"appliance.w")[0]
        self.assertEqual(b.origin,BindingOrigin.ADAPTER)
        self.assertEqual(b.disposition,BindingDisposition.CANDIDATE)
    def test_identity_rename_recycle_disabled(self):
        original=inventory(ent("light.a",id="stable",name="客厅吸顶灯",area_id="living"))
        b=candidates(p.discover_provider_roles(original),"lights.living_ceiling")[0]
        renamed=inventory(ent("light.b",id="stable"),ent("light.a",id="replacement"))
        r=p.inspect_binding(b,renamed)[0][1][0]
        self.assertEqual(r.resolved.entity_id,"light.b")
        self.assertEqual(r.status,ResolutionStatus.TEMPORARY)
        recycled=inventory(ent("light.a",id="replacement"))
        self.assertEqual(p.inspect_binding(b,recycled)[0][1][0].status,ResolutionStatus.MISSING)
        disabled=inventory(ent("light.a",id="stable",disabled_by="user"))
        self.assertEqual(p.inspect_binding(b,disabled)[0][1][0].status,ResolutionStatus.DISABLED)
    def test_home_import_and_empty_family(self):
        with patch.object(legacy,"extract",return_value=fixture()):
            view=legacy.discover_provider_roles(inventory(),legacy_sources={"LuxeHomeQuery":"fixture"})
        self.assertFalse(view.issues)
        self.assertEqual(len(view.proposals),len([k for k in p.GROUPS if k.startswith("home.")]))
        self.assertIn("home.family.爷爷",view.empty)
        self.assertTrue(dict(candidates(view,"home.lid")[0].options)["invert_contact"])
        b=candidates(view,"home.presence.玄关")[0]
        self.assertEqual(dict(b.options)["sensor_kind"],"es3")
        self.assertEqual({r.role for r in b.roles},{"presence","lux","present","absent"})
    def test_invalid_legacy_atomic_and_domain_guard(self):
        d={"w":{"name":"Washer","ids":{"power":"switch.test"}},"m":{"name":"AC","ids":{"main":"switch.wrong"}}}
        with patch.object(legacy,"extract",return_value=d):
            view=legacy.discover_provider_roles(inventory(),legacy_sources={"LuxeApplianceQuery":"bad"})
        self.assertEqual(view.issues,("provider_legacy_schema_invalid",))
        self.assertFalse(view.proposals)
        with self.assertRaises(ValueError):
            p.proposal("appliance.w",{"power":(EntityRef("sensor.wrong"),)},BindingOrigin.MANUAL)
    def test_unverified_template_rejected(self):
        view=legacy.discover_provider_roles(inventory(),legacy_sources={"LuxeLightQuery":"{{ 1 }}"})
        self.assertFalse(view.proposals)
        self.assertEqual(view.issues,("provider_legacy_schema_invalid",))

    def test_verified_utility_source_retains_all_roles_and_history(self):
        from test_v100_utility_parity import SOURCE
        profile=legacy.utility_extract(SOURCE)
        view=legacy.discover_provider_roles(inventory(),legacy_sources={"LuxeUtilityQuery":SOURCE})
        self.assertFalse(view.issues)
        self.assertEqual(len(view.proposals),4)
        self.assertEqual(sum(len(b.roles) for b in view.proposals),len(profile.refs))
        for key in ("j","l"):
            b=candidates(view,"utility.e."+key)[0]
            self.assertEqual(b.name,profile.labels[key])
            self.assertEqual(next(r.entities[0] for r in b.roles if r.role=="history"),profile.refs["h."+key])
        self.assertEqual(legacy.discover_provider_roles(inventory(),legacy_sources={"LuxeUtilityQuery":SOURCE+"changed"}).issues,("provider_legacy_schema_invalid",))

    def test_verified_light_role_identity_and_no_unregistered_alias(self):
        d={"light.test":["客厅吸顶灯","ke_ting"],"light.other":["未知灯","ke_ting"]}
        with patch.object(legacy,"extract",return_value=d):
            view=legacy.discover_provider_roles(inventory(ent("light.test",id="known")),legacy_sources={"LuxeLightQuery":"fixture"})
        self.assertEqual(view.issues,("legacy_light_role_unresolved",))
        b=candidates(view,"lights.living_ceiling")[0]
        self.assertEqual(b.roles[0].entities[0].registry_id,"known")
        self.assertEqual(dict(b.options)["scope"],"ke_ting")

    def test_beta_exact_area_aliases_and_generic_fixture_names(self):
        areas=(NS(id="living",name="Living Room"),NS(id="master",name="Primary Bedroom"),
               NS(id="other",name="Bedroom"),NS(id="hall",name="走廊"))
        i=scan((ent("light.living",name="Ceiling Light",area_id="living"),
                ent("light.master",name="吸顶灯",area_id="master"),
                ent("light.unknown",name="Ceiling Light",area_id="other"),
                ent("light.hall",name="Downlight",area_id="hall"),
                ent("light.similar",name="Ceiling Light Backup",area_id="living"),
                ent("light.group",name="Ceiling Light",area_id="living",platform="group"),
                ent("light.hidden",name="Ceiling Light",area_id="living",hidden_by="user")),
               (),areas,())
        v=p.discover_configured_roles(i)
        for cid,eid in (("living_ceiling","light.living"),("master_ceiling","light.master"),
                        ("hall_downlight","light.hall")):
            for prefix in ("lights.","home.light."):
                found=candidates(v,prefix+cid)
                self.assertEqual(len(found),1)
                self.assertEqual(found[0].roles[0].entities[0].entity_id,eid)
                self.assertEqual(found[0].disposition,BindingDisposition.CANDIDATE)
        self.assertFalse(candidates(v,"lights.secondary_ceiling"))

    def test_beta_area_aliases_preserve_ambiguity_and_distinct_room_semantics(self):
        areas=(NS(id="a",name="客厅"),NS(id="b",name="Living Room"),
               NS(id="c",name="Living and Dining Room"))
        i=scan((ent("light.a",name="Ceiling Light",area_id="a"),
                ent("light.b",name="Ceiling Light",area_id="b"),
                ent("light.c",name="Ceiling Light",area_id="c")),(),areas,())
        v=p.discover_configured_roles(i)
        self.assertEqual(len(candidates(v,"lights.living_ceiling")),2)
        self.assertIn("lights.living_ceiling",v.ambiguous)
        self.assertFalse(any(e.entity_id=="light.c" for b in v.proposals for r in b.roles for e in r.entities))

    def test_beta_named_climate_fan_and_paired_sensors(self):
        areas=(NS(id="a",name="Master Bedroom"),NS(id="b",name="Dining Room"),
               NS(id="c",name="Living and Dining Room"))
        i=scan((ent("climate.ac",name="Air Conditioner",area_id="a"),
                ent("climate.heat",name="Thermostat",area_id="a"),
                ent("fan.dining",name="Ceiling Fan",area_id="b"),
                ent("sensor.t",device_id="d",device_class="temperature",unit_of_measurement="°C"),
                ent("sensor.h",device_id="d",device_class="humidity",unit_of_measurement="%")),
               (dev(id="d",area_id="c"),),areas,())
        v=p.discover_configured_roles(i)
        self.assertEqual(len(candidates(v,"appliance.m")),1)
        self.assertEqual(candidates(v,"appliance.m")[0].roles[0].entities[0].entity_id,"climate.ac")
        self.assertEqual(len(candidates(v,"appliance.f")),1)
        self.assertEqual(len(candidates(v,"home.environment.客餐厅")),1)
        self.assertFalse(candidates(v,"home.environment.主卧"))

    def test_beta_production_adapter_entry_uses_exact_rules_and_requires_review(self):
        from dataclasses import replace
        rule=AdapterRule("test.washer","washer","Synthetic","model","test",
                        (RoleRule("power","switch","power"),RoleRule("phase","sensor","phase")))
        route=((rule.id,"appliance.w"),)
        i=inventory(ent("switch.w",translation_key="power"),ent("sensor.w",translation_key="phase"),
                    devices=(dev(manufacturer="Synthetic",model_id="model"),))
        self.assertFalse(candidates(p.discover_configured_roles(i),"appliance.w"))
        v=p.discover_configured_roles(i,rules=(rule,),routes=route)
        b=candidates(v,"appliance.w")[0]
        self.assertEqual(b.disposition,BindingDisposition.CANDIDATE)
        self.assertEqual(b.origin,BindingOrigin.ADAPTER)
        self.assertFalse(b.entities_for("power"))
        for r,rr in (((replace(rule,auto_confirm=True),),route),((rule,),()),
                     ((rule,),(("wrong","appliance.w"),))):
            with self.assertRaises(ValueError):
                p.discover_configured_roles(i,rules=r,routes=rr)

    def test_beta_adapter_issues_are_exposed_and_config_entities_rejected(self):
        rule=AdapterRule("test.washer","washer","Synthetic","model","test",
                        (RoleRule("power","switch","power"),RoleRule("phase","sensor","phase")))
        route=((rule.id,"appliance.w"),)
        d=dev(manufacturer="Synthetic",model_id="model")
        for es,issue in (
            ((ent("switch.w",translation_key="power",entity_category="config"),
              ent("sensor.w",translation_key="phase")),"provider_adapter_entity_invalid"),
            ((ent("switch.w",translation_key="power"),ent("switch.other",translation_key="power"),
              ent("sensor.w",translation_key="phase")),"missing_or_ambiguous_role")):
            v=p.discover_configured_roles(inventory(*es,devices=(d,)),rules=(rule,),routes=route)
            self.assertFalse(candidates(v,"appliance.w"))
            self.assertIn(issue,v.issues)
