import unittest
from dataclasses import replace
from test_v100_discovery_scanner import ent,dev,state,AREAS
from nexora_menu_test.discovery.scanner import scan
from nexora_menu_test.discovery.classifier import classify,classify_inventory
from nexora_menu_test.core.bindings import BindingDisposition
from nexora_menu_test.core.targets import TargetKind

class ClassifierTests(unittest.TestCase):
    def classify(self,eid="light.test",**kwargs):
        return classify(scan((ent(eid,**kwargs),),(dev(),),AREAS,()).entities[0])

    def test_standard_light_not_dependent_on_live_state(self):
        b=self.classify()
        self.assertEqual(b.kind,"light")
        self.assertEqual(b.disposition,BindingDisposition.ACTIVE)
        self.assertEqual(b.target.kind,TargetKind.FIXTURE)
        self.assertEqual(b.entities_for("light")[0].entity_id,"light.test")

    def test_group_requires_confirmation(self):
        self.assertEqual(self.classify(platform="group").disposition,BindingDisposition.CANDIDATE)

    def test_runtime_only_requires_confirmation(self):
        b=classify(scan((),(),(),(state(),)).entities[0])
        self.assertEqual(b.disposition,BindingDisposition.CANDIDATE)

    def test_climate_fan_lock(self):
        for domain in ("climate","fan","lock"):
            b=self.classify(domain+".test")
            self.assertEqual(b.adapter_id,"ha."+domain)
            self.assertEqual(b.disposition,BindingDisposition.ACTIVE)

    def test_contact_never_inferred_as_window_or_lid(self):
        for cls in ("door","window","opening"):
            b=self.classify("binary_sensor.test",device_class=cls,original_name="窗户")
            self.assertEqual(b.kind,"sensor_contact")
            self.assertEqual(b.disposition,BindingDisposition.CANDIDATE)
            self.assertEqual(b.entities_for("contact"),())

    def test_motion_and_presence_are_distinct(self):
        m=self.classify("binary_sensor.a",device_class="motion")
        p=self.classify("binary_sensor.b",device_class="presence")
        self.assertNotEqual(m.kind,p.kind)
        self.assertEqual(m.roles[0].role,"motion")

    def test_temperature_not_assumed_room_sensor(self):
        b=self.classify("sensor.hot",device_class="temperature")
        self.assertEqual(b.disposition,BindingDisposition.CANDIDATE)

    def test_person_and_tracker_not_assumed_wifi(self):
        b=self.classify("person.someone")
        self.assertEqual(b.target.kind,TargetKind.PERSON)
        self.assertEqual(b.disposition,BindingDisposition.CANDIDATE)
        self.assertEqual(self.classify("device_tracker.someone").kind,"presence_source")

    def test_no_guessing_from_name(self):
        self.assertIsNone(self.classify("switch.test",original_name="客厅灯"))
        self.assertIsNone(self.classify("sensor.test",device_class="energy",original_name="电费"))
        self.assertIsNone(self.classify("light.test",disabled_by="user"))
        self.assertIsNone(self.classify("light.test",hidden_by="user"))
        self.assertIsNone(self.classify("fan.test",entity_category="diagnostic"))
        self.assertEqual(self.classify("sensor.test",device_class="battery",entity_category="diagnostic").kind,"sensor_battery")

    def test_entity_rename_retains_target(self):
        a=self.classify("light.a",id="stable")
        b=self.classify("light.b",id="stable")
        self.assertEqual(a.target,b.target)

    def test_curtain_vs_unknown_cover(self):
        self.assertEqual(self.classify("cover.test",device_class="curtain").kind,"curtain")
        self.assertEqual(self.classify("cover.test",device_class="garage").disposition,BindingDisposition.CANDIDATE)

    def test_arbitrary_fixture_counts_no_fixed_rooms(self):
        inventory=scan(tuple(ent("light.test_"+str(i)) for i in range(31)),(dev(),),AREAS,())
        found=classify_inventory(inventory)
        self.assertEqual(len(found),31)
        self.assertEqual(len({x.target for x in found}),31)
