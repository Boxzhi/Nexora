import unittest
from dataclasses import replace, FrozenInstanceError
import test_menu
from nexora_menu_test.core.targets import TargetKind, TargetRef
from nexora_menu_test.core.bindings import (EntityRef, RoleBinding, DeviceBinding,
    BindingOrigin, BindingDisposition, BindingSnapshot)

T=TargetRef(TargetKind.DEVICE,"test-device")
E=EntityRef("sensor.test_power","registry-1")
R=RoleBinding("power",(E,))

def binding(**kwargs):
    values=dict(target=T,kind="washer",name="Test washer",adapter_id="test-adapter",
                roles=(R,),origin=BindingOrigin.MANUAL,disposition=BindingDisposition.ACTIVE)
    values.update(kwargs)
    return DeviceBinding(**values)

class BindingModelTests(unittest.TestCase):
    def test_rename_preserves_registry_identity(self):
        renamed=replace(E,entity_id="sensor.renamed")
        self.assertEqual(E.identity,renamed.identity)
        with self.assertRaises(ValueError):
            RoleBinding("power",(E,renamed))

    def test_multiple_entities_per_role(self):
        second=EntityRef("device_tracker.test_second")
        role=RoleBinding("presence",(EntityRef("device_tracker.test_first"),second))
        b=binding(roles=(role,))
        self.assertEqual(b.entities_for("presence"),role.entities)
        self.assertEqual(b.entities_for("missing"),())

    def test_shared_entity_different_attributes(self):
        a=replace(E,attribute="temperature")
        b=replace(E,attribute="humidity")
        self.assertEqual(len(RoleBinding("environment",(a,b)).entities),2)

    def test_candidates_not_executable(self):
        b=binding(disposition=BindingDisposition.CANDIDATE)
        s=BindingSnapshot(1,(b,))
        self.assertEqual(s.get(T),b)
        self.assertIsNone(s.active(T))
        self.assertEqual(b.entities_for("power"),())

    def test_excluded_tombstone_not_executable(self):
        b=binding(disposition=BindingDisposition.EXCLUDED,roles=())
        s=BindingSnapshot(2,(b,))
        self.assertEqual(s.get(T).disposition,BindingDisposition.EXCLUDED)
        self.assertIsNone(s.active(T))
        with self.assertRaises(ValueError):
            binding(disposition=BindingDisposition.EXCLUDED)

    def test_invalid_references(self):
        for value in ("sensor","sensor.","sensor.foo bar","Sensor.foo"):
            with self.subTest(value=value),self.assertRaises(ValueError):
                EntityRef(value)
        with self.assertRaises(ValueError):
            RoleBinding("power",())
        with self.assertRaises(ValueError):
            binding(roles=(R,R))
        with self.assertRaises(ValueError):
            binding(roles=())

    def test_snapshot_rejects_duplicates_and_invalid_revision(self):
        b=binding()
        for revision,bindings in [(1,(b,b)),(-1,(b,)),(True,(b,)),(1,[b])]:
            with self.subTest(revision=revision),self.assertRaises(ValueError):
                BindingSnapshot(revision,bindings)

    def test_immutable_snapshot(self):
        b=binding()
        s=BindingSnapshot(1,(b,))
        self.assertEqual(s.active(T),b)
        with self.assertRaises(FrozenInstanceError):
            s.revision=2
