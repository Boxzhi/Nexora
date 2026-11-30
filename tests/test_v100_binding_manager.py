import unittest
from dataclasses import replace
from test_v100_discovery_scanner import ent,dev,AREAS
from test_v100_binding_storage import Backend
from nexora_menu_test.discovery.scanner import scan
from nexora_menu_test.discovery.classifier import classify_inventory
from nexora_menu_test.discovery.storage import BindingStorage,decode,encode
from nexora_menu_test.discovery.manager import BindingManager,reconcile
from nexora_menu_test.core.bindings import BindingOrigin,BindingDisposition,BindingSnapshot
from nexora_menu_test.core.targets import TargetRef,TargetKind

def inv(*entities):
    return scan(entities,(dev(),),AREAS,())

class ManagerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.inventory=inv(ent("light.test"),ent("binary_sensor.contact",device_class="door"))
        self.light,self.contact=sorted(classify_inventory(self.inventory),key=lambda b:b.kind)
        self.backend=Backend()
        self.storage=BindingStorage(self.backend)
        await self.storage.async_load()
        self.manager=BindingManager(self.storage)

    async def test_manual_use_overrides_discovery(self):
        lid=replace(self.contact,kind="toilet_lid",adapter_id="legacy.toilet_lid",options=(("invert_contact",True),))
        await self.manager.async_confirm(lid,self.inventory,expected_revision=0,manual=True)
        result=reconcile(self.storage.snapshot,(self.contact,self.light))
        self.assertEqual(result.snapshot.active(lid.target).kind,"toilet_lid")
        self.assertEqual(result.snapshot.active(lid.target).origin,BindingOrigin.MANUAL)
        self.assertEqual(self.backend.writes,1)

    async def test_exclusion_survives_rename_and_alternative_target(self):
        await self.manager.async_exclude(self.light,expected_revision=0)
        saved=decode(encode(self.storage.snapshot))
        renamed=classify_inventory(inv(ent("light.renamed",id="reg-light.test")))[0]
        alternative=replace(renamed,target=TargetRef(TargetKind.FIXTURE,"alternative"))
        result=reconcile(saved,(renamed,alternative))
        self.assertIsNone(result.snapshot.active(renamed.target))
        self.assertIsNone(result.snapshot.get(alternative.target))
        self.assertEqual(len(saved.bindings[0].excluded_refs),1)
        await self.manager.async_clear_override(self.light.target,expected_revision=1)
        self.assertIsNotNone(reconcile(self.storage.snapshot,(renamed,)).snapshot.active(renamed.target))

    async def test_candidate_confirmation_does_not_guess_missing_entity(self):
        with self.assertRaises(ValueError):
            await self.manager.async_confirm(self.contact,inv(),expected_revision=0)
        self.assertEqual(self.backend.writes,0)
        await self.manager.async_confirm(self.contact,self.inventory,expected_revision=0)
        self.assertEqual(self.storage.snapshot.active(self.contact.target).origin,BindingOrigin.CONFIRMED)
        with self.assertRaises(ValueError):
            await self.manager.async_confirm(self.light,self.inventory,expected_revision=0)

    async def test_confirmation_resolves_stable_id_after_rename(self):
        newer=inv(ent("light.renamed",id="reg-light.test"))
        await self.manager.async_confirm(self.light,newer,expected_revision=0)
        self.assertEqual(self.storage.snapshot.active(self.light.target).roles[0].entities[0].entity_id,"light.renamed")

    async def test_legacy_candidate_does_not_replace_verified_active_light(self):
        legacy=replace(self.light,origin=BindingOrigin.LEGACY,disposition=BindingDisposition.CANDIDATE,name="Old name")
        result=reconcile(BindingSnapshot(0),(legacy,self.light))
        self.assertEqual(result.snapshot.active(self.light.target),self.light)
        self.assertIn(legacy,result.alternatives)
        self.assertEqual(self.backend.writes,0)

    async def test_legacy_purpose_preferred_among_candidates(self):
        lid=replace(self.contact,origin=BindingOrigin.LEGACY,kind="toilet_lid")
        result=reconcile(BindingSnapshot(0),(self.contact,lid))
        self.assertEqual(result.snapshot.get(lid.target),lid)
        self.assertIsNone(result.snapshot.active(lid.target))

    async def test_duplicate_active_sources_do_not_double_count(self):
        alternative=replace(self.light,target=TargetRef(TargetKind.FIXTURE,"alternative"))
        result=reconcile(BindingSnapshot(0),(self.light,alternative))
        self.assertEqual(result.snapshot.bindings,())
        self.assertIn("duplicate_automatic_source",result.issues)

    async def test_shared_appliance_light_preserved(self):
        appliance=replace(self.light,target=TargetRef(TargetKind.DEVICE,"appliance"),
                          kind="bathroom_heater",origin=BindingOrigin.ADAPTER)
        result=reconcile(BindingSnapshot(0),(self.light,appliance))
        self.assertEqual(len(result.snapshot.bindings),2)
