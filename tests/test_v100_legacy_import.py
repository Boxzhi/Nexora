import unittest
from unittest.mock import patch
from test_v100_discovery_scanner import ent,dev,AREAS
from nexora_menu_test.discovery.scanner import scan
from nexora_menu_test.discovery.legacy_import import import_templates
from nexora_menu_test.core.bindings import BindingDisposition
from nexora_menu_test.core.targets import TargetKind

MODULE="nexora_menu_test.discovery.legacy_import"

def inventory():
    return scan((ent("light.test"),ent("binary_sensor.lid"),ent("sensor.temp")),
                (dev(),),AREAS,())

HOME={"family":{"Member":["device_tracker.test"],"Unbound":[]},
      "climate":{"Room":{"temp":"sensor.temp","hum":"sensor.hum"}},
      "rooms":{"Room":{"kind":"es3","presence":"binary_sensor.presence","lux":"sensor.lux","present":"","absent":""}},
      "batteries":{},"water":{},"curtains":{},"lock":"lock.test","lockevent":"event.lock",
      "lid":"binary_sensor.lid","heater":"water_heater.test"}

UTILITY="""{% set u = utility_kind|default('') %}
{% set m = utility_metric|default('') %}
{% set p = luxe_utility_property|default('j') %}
{% set per = utility_period|default('') %}
{% set name = {'j':'Home','l':'Other'}.get(p) %}
{% set suffix = {'j':'one','l':'two'}.get(p) %}
{% set g = 'sensor.test_gas_' %}
{% set w = 'sensor.test_water_' %}
{% set em = {'balance':['balance','electricity_balance','CNY','money','']} %}
{% set gm = {'balance':['balance','balance','CNY','money','']} %}
"""

class ImportTests(unittest.TestCase):
    def test_lights_preserve_scope_and_identity(self):
        with patch(MODULE+".extract",return_value={"light.test":["Test","room"]}):
            r=import_templates({"LuxeLightQuery":"test"},inventory())
        b=r.bindings[0]
        self.assertEqual(b.target.kind,TargetKind.FIXTURE)
        self.assertEqual(b.target.id,"registry:reg-light.test")
        self.assertEqual(dict(b.options),{"legacy_scope":"room"})
        self.assertEqual(b.disposition,BindingDisposition.CANDIDATE)

    def test_appliance_roles_not_guessed(self):
        with patch(MODULE+".extract",return_value={"w":{"name":"Washer","ids":{"power":"switch.power","phase":"sensor.phase"}}}):
            r=import_templates({"LuxeApplianceQuery":"test"},inventory())
        self.assertEqual({x.role for x in r.bindings[0].roles},{"power","phase"})
        self.assertEqual(r.bindings[0].adapter_id,"legacy.washer")

    def test_home_special_purposes_and_unbound(self):
        with patch(MODULE+".extract",return_value=HOME):
            r=import_templates({"LuxeHomeQuery":"test"},inventory())
        by_kind={b.kind:b for b in r.bindings}
        self.assertEqual(dict(by_kind["toilet_lid"].options),{"invert_contact":True})
        self.assertNotIn("window",by_kind)
        people=[b for b in r.bindings if b.kind=="person"]
        self.assertEqual(len(people),2)
        self.assertFalse(people[1].roles)
        self.assertEqual(dict(people[0].options),{"presence_policy":"wifi_any"})

    def test_unknown_and_malformed_template_atomic(self):
        for data in (None,{"light.test":["Test","room"],"bad":["Bad","room"]}):
            with patch(MODULE+".extract",return_value=data):
                r=import_templates({"LuxeLightQuery":"test"},inventory())
            self.assertEqual(r.bindings,())
            self.assertIn("legacy_lights_unrecognized",r.issues)

    def test_static_utility_accounts_only(self):
        r=import_templates({"LuxeUtilityQuery":UTILITY},inventory())
        self.assertEqual(len(r.bindings),4)
        self.assertEqual([b.target.id for b in r.bindings],
                         ["legacy:e:j","legacy:e:l","legacy:g:j","legacy:w:j"])
        self.assertEqual(r.bindings[1].roles[0].entities[0].entity_id,"sensor.electricity_balance_two")
        self.assertIn("utility_history_not_imported",r.issues)
        self.assertTrue(all(b.disposition==BindingDisposition.CANDIDATE for b in r.bindings))

    def test_dynamic_utility_not_evaluated(self):
        r=import_templates({"LuxeUtilityQuery":UTILITY.replace("'sensor.test_gas_'","states('sensor.bad')")},inventory())
        self.assertEqual(r.bindings,())
        self.assertIn("legacy_utilities_unrecognized",r.issues)

    def test_nonblank_output_is_not_ignored(self):
        source=UTILITY.replace("{% set g", "{{ states('sensor.test') }}\n{% set g")
        r=import_templates({"LuxeUtilityQuery":source},inventory())
        self.assertEqual(r.bindings,())
        self.assertEqual(r.issues,("legacy_utilities_unrecognized",))
