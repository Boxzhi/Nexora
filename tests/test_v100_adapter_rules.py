import unittest
from dataclasses import replace
from test_v100_discovery_scanner import ent,dev,AREAS
from nexora_menu_test.discovery.scanner import scan
from nexora_menu_test.discovery.adapters import AdapterRule,RoleRule,discover_adapters
from nexora_menu_test.core.bindings import BindingDisposition

RULE=AdapterRule("test.washer","washer","Synthetic","model-1","test",
    (RoleRule("power","switch","power"),RoleRule("phase","sensor","phase"),
     RoleRule("extra","sensor","extra",required=False)))

def inventory(entities=None,**kwargs):
    values={"manufacturer":"Synthetic","model_id":"model-1"}
    values.update(kwargs)
    if entities is None:
        entities=(ent("switch.power",translation_key="power"),ent("sensor.phase",translation_key="phase"))
    return scan(entities,(dev(**values),),AREAS,())

class AdapterTests(unittest.TestCase):
    def test_exact_signature_and_roles(self):
        bindings,issues=discover_adapters(inventory(),(RULE,))
        self.assertEqual(issues,())
        self.assertEqual(len(bindings),1)
        b=bindings[0]
        self.assertEqual(b.adapter_id,"test.washer")
        self.assertEqual(b.disposition,BindingDisposition.CANDIDATE)
        self.assertEqual([r.role for r in b.roles],["power","phase"])

    def test_verified_rule_can_activate_offline(self):
        b=discover_adapters(inventory(),(replace(RULE,auto_confirm=True),))[0][0]
        self.assertEqual(b.disposition,BindingDisposition.ACTIVE)
        self.assertEqual(b.entities_for("phase")[0].entity_id,"sensor.phase")

    def test_manufacturer_or_name_alone_not_enough(self):
        self.assertEqual(discover_adapters(inventory(model_id="wrong"),(RULE,)),((),()))
        self.assertEqual(discover_adapters(inventory(manufacturer="Other"),(RULE,)),((),()))
        i=inventory((ent("switch.power",original_name="power"),ent("sensor.phase",original_name="phase")))
        self.assertEqual(discover_adapters(i,(RULE,)),((),("missing_or_ambiguous_role",)))

    def test_ambiguous_roles_and_adapters(self):
        i=inventory((ent("switch.a",translation_key="power"),ent("switch.b",translation_key="power"),
                     ent("sensor.phase",translation_key="phase")))
        self.assertEqual(discover_adapters(i,(RULE,)),((),("missing_or_ambiguous_role",)))
        self.assertEqual(discover_adapters(inventory(),(RULE,replace(RULE,id="other"))),
                         ((),("ambiguous_adapter",)))

    def test_disabled_role_not_used(self):
        i=inventory((ent("switch.power",translation_key="power",disabled_by="user"),
                     ent("sensor.phase",translation_key="phase")))
        self.assertEqual(discover_adapters(i,(RULE,)),((),("missing_or_ambiguous_role",)))

    def test_no_unverified_builtins(self):
        self.assertEqual(discover_adapters(inventory()),((),()))

    def test_duplicate_rules_rejected(self):
        with self.assertRaises(ValueError):
            discover_adapters(inventory(),(RULE,RULE))
