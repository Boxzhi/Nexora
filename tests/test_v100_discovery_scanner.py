import unittest
from types import SimpleNamespace as NS
import test_menu
from nexora_menu_test.discovery.scanner import scan

def ent(eid="light.test",**kwargs):
    values=dict(entity_id=eid,id="reg-"+eid,name=None,original_name="Test",
        platform="test",device_id="d",area_id=None,device_class=None,
        original_device_class=None,unit_of_measurement=None,entity_category=None,
        disabled_by=None,hidden_by=None,capabilities=None)
    values.update(kwargs)
    return NS(**values)

def dev(**kwargs):
    values=dict(id="d",name="Device",name_by_user=None,area_id="a",
        manufacturer="Brand",model="Model",model_id=None,disabled_by=None)
    values.update(kwargs)
    return NS(**values)

def state(eid="light.test",status="off",**attrs):
    return NS(entity_id=eid,state=status,attributes=attrs)

AREAS=(NS(id="a",name="Area"),NS(id="b",name="Other"))

class ScannerTests(unittest.TestCase):
    def test_area_precedence_and_stable_id(self):
        a=scan((ent(),ent("light.other",area_id="b")),(dev(),),AREAS,())
        m={e.ref.entity_id:e for e in a.entities}
        self.assertEqual(m["light.test"].area_id,"a")
        self.assertEqual(m["light.other"].area_id,"b")
        self.assertEqual(m["light.test"].ref.registry_id,"reg-light.test")

    def test_unavailable_registered_kept(self):
        s=scan((ent(capabilities={"supported_color_modes":["onoff"]}),),(dev(),),AREAS,
               (state(status="unavailable"),))
        self.assertFalse(s.entities[0].available)
        self.assertEqual(s.entities[0].color_modes,{"onoff"})

    def test_hidden_disabled_and_runtime_only(self):
        s=scan((ent(hidden_by="user"),ent("light.disabled",disabled_by="user")),(dev(),),AREAS,
            (state("light.disabled"),state("light.yaml",friendly_name="YAML")))
        m={e.ref.entity_id:e for e in s.entities}
        self.assertTrue(m["light.test"].hidden)
        self.assertTrue(m["light.disabled"].disabled)
        self.assertIsNone(m["light.yaml"].ref.registry_id)
        self.assertEqual(len(m),3)

    def test_device_disabled(self):
        self.assertTrue(scan((ent(),),(dev(disabled_by="user"),),AREAS,()).entities[0].disabled)

    def test_no_raw_state_or_sensitive_attributes(self):
        s=scan((ent(),),(dev(),),AREAS,(state(supported_color_modes=["color_temp"],token="secret"),))
        self.assertEqual(s.entities[0].color_modes,{"color_temp"})
        self.assertNotIn("secret",repr(s))
        self.assertFalse(hasattr(s.entities[0],"state"))

    def test_invalid_modes_not_authoritative(self):
        s=scan((ent(),),(dev(),),AREAS,(state(supported_color_modes=["invalid"]),))
        self.assertIsNone(s.entities[0].color_modes)

    def test_dangling_area_not_guessed(self):
        s=scan((ent(area_id="gone"),),(dev(),),AREAS,())
        self.assertIsNone(s.entities[0].area_id)

    def test_duplicate_registry_identity_rejected(self):
        with self.assertRaises(ValueError):
            scan((ent(),ent("light.other",id="reg-light.test")),(dev(),),AREAS,())


class ScannerRegistryApiTests(unittest.TestCase):
    def test_device_collection_iterates_entries_without_mapping(self):
        from types import ModuleType
        from unittest.mock import patch
        import sys
        from nexora_menu_test.discovery.scanner import async_scan

        class Devices:
            def __iter__(self):
                return iter((dev(),))
            def values(self):
                raise AssertionError("Deprecated device registry mapping API")

        ha=ModuleType("homeassistant")
        helpers=ModuleType("homeassistant.helpers")
        helpers.entity_registry=NS(async_get=lambda _:NS(entities={"light.test":ent()}))
        helpers.device_registry=NS(async_get=lambda _:NS(devices=Devices()))
        helpers.area_registry=NS(async_get=lambda _:NS(areas={a.id:a for a in AREAS}))
        ha.helpers=helpers
        hass=NS(states=NS(async_all=lambda:[state()]))
        with patch.dict(sys.modules,{"homeassistant":ha,"homeassistant.helpers":helpers}):
            inventory=async_scan(hass)
        self.assertEqual(len(inventory.devices),1)
        self.assertEqual(inventory.entities[0].area_id,"a")
        self.assertTrue(inventory.entities[0].available)
