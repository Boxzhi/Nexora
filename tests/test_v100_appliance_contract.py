import json
import unittest
from pathlib import Path
import test_menu
from nexora_menu_test.providers.appliances.contract import CAPABILITIES, METRICS, ROLES, TEMPLATE_FINGERPRINT
from nexora_menu_test.binding_extractor import SCHEMAS

ROOT=Path(__file__).resolve().parents[1]/"custom_components"/"nexora"

class ApplianceContractTests(unittest.TestCase):
    def test_exact_catalog_slot_inventory(self):
        catalog=json.loads((ROOT/"catalogs"/"appliance.json").read_text())
        actual={}
        for cap in catalog["capabilities"]:
            self.assertEqual(cap["intent"],"LuxeApplianceQuery")
            self.assertIs(cap["read_only"],True)
            self.assertEqual(set(cap["slots"]),{"luxe_appliance_device","luxe_appliance_query"})
            actual[cap["id"]]=(cap["slots"]["luxe_appliance_device"],cap["slots"]["luxe_appliance_query"])
        self.assertEqual(actual,dict(CAPABILITIES))
        self.assertEqual(len(actual),78)
        self.assertEqual(len(set(actual.values())),78)
        self.assertEqual({d:len(v) for d,v in METRICS.items()},
            {"w":19,"m":8,"s":8,"ac":4,"b":16,"a":5,"f":5,"p":13})
    def test_fingerprint_and_exact_role_inventory(self):
        self.assertEqual(SCHEMAS["LuxeApplianceQuery"],("devices",TEMPLATE_FINGERPRINT))
        self.assertEqual({k:len(v) for k,v in ROLES.items()},
            {"w":21,"m":1,"s":1,"b":17,"a":8,"f":3,"p":13})
        for roles in ROLES.values():
            self.assertEqual(len(set(roles)),len(roles))
