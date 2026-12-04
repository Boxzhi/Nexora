"""Schema-1 opening migration and atomic-write regression coverage."""
import unittest
from dataclasses import replace
from test_v100_binding_storage import Backend
from nexora_menu_test.core.bindings import (
    BindingDisposition, BindingOrigin, BindingSnapshot, EntityRef,
)
from nexora_menu_test.discovery.provider_roles import proposal
from nexora_menu_test.discovery.storage import BindingStorage, encode, decode
from nexora_menu_test.discovery.openings import (
    OpeningCandidate, OpeningKind, OpeningPurpose, ContactSemantics,
    opening_binding, plan_opening_migration, commit_opening_migration,
    target_for, validate_opening_binding,
)

def active(cid,roles,**kwargs):
    return replace(proposal(cid,roles,BindingOrigin.CONFIRMED,**kwargs),
                   disposition=BindingDisposition.ACTIVE)

def legacy():
    curtain=active("home.curtain.主卧",{"cover":(EntityRef("cover.a","a"),)},name="遮光帘")
    lid=active("home.lid",{"contact":(EntityRef("sensor.lid","b"),),
                          "lid_event":(EntityRef("event.lid","c"),)},options=(("invert_contact",True),))
    other=active("utility.e.j",{"balance":(EntityRef("sensor.balance","d"),)})
    exclusion=replace(proposal("home.curtain.次卧",{},BindingOrigin.MANUAL),
                      disposition=BindingDisposition.EXCLUDED)
    return BindingSnapshot(9,(curtain,lid,other,exclusion))

class OpeningStorage(unittest.IsolatedAsyncioTestCase):
    def test_pure_migration_preserves_semantics_and_unrelated_bindings(self):
        before=legacy()
        planned=plan_opening_migration(before)
        self.assertEqual(planned.revision,10)
        self.assertEqual(planned.bindings[2:],before.bindings[2:])
        a,b=planned.bindings[:2]
        self.assertEqual(a.name,"遮光帘")
        self.assertEqual(a.roles,before.bindings[0].roles)
        self.assertEqual(b.roles,before.bindings[1].roles)
        self.assertEqual(dict(b.options)["open_value"],"关着")
        self.assertEqual(dict(b.options)["closed_value"],"开着")
        self.assertEqual(dict(b.options)["event_strategy"],"legacy_lid")
        self.assertEqual(a.target,target_for(OpeningKind.CURTAIN,EntityRef("cover.renamed","a")))
        self.assertEqual(plan_opening_migration(planned),planned)
        self.assertEqual(decode(encode(planned)),planned)
        self.assertEqual(encode(planned)["schema"],1)

    def test_custom_use_and_exclusion_survive_roundtrip(self):
        c=OpeningCandidate(OpeningKind.CONTACT,EntityRef("binary_sensor.d","x"),"鞋柜门",None,None,True)
        b=opening_binding(c,semantics=ContactSemantics(OpeningPurpose.CUSTOM,"off","on","鞋柜"),
                          include_overview=False)
        self.assertEqual(dict(b.options)["custom_purpose"],"鞋柜")
        self.assertEqual(dict(b.options)["open_value"],"off")
        excluded=replace(b,roles=(),disposition=BindingDisposition.EXCLUDED,excluded_refs=(c.ref,))
        s=BindingSnapshot(1,(excluded,))
        self.assertEqual(decode(encode(s)),s)
        self.assertFalse(s.active(b.target))
        with self.assertRaises(ValueError):
            opening_binding(c)
        with self.assertRaises(ValueError):
            validate_opening_binding(replace(b,options=tuple((k,v) for k,v in b.options if k!="purpose")))

    def test_preserve_event_only_lid_and_group_exclusions(self):
        lid=active("home.lid",{"lid_event":(EntityRef("event.lid"),)},options=(("invert_contact",True),))
        excluded=replace(legacy().bindings[3],excluded_refs=(EntityRef("cover.x"),EntityRef("cover.y")))
        s=BindingSnapshot(3,(lid,excluded))
        self.assertIs(plan_opening_migration(s),s)

    def test_conflicting_migration_fails_without_mutation(self):
        s=legacy()
        ref=s.bindings[0].roles[0].entities[0]
        duplicate=opening_binding(OpeningCandidate(OpeningKind.CURTAIN,ref,"重复",None,None,True))
        combined=BindingSnapshot(s.revision,(*s.bindings,duplicate))
        with self.assertRaises(ValueError):
            plan_opening_migration(combined)
        self.assertEqual(combined.bindings[0],s.bindings[0])

    async def test_explicit_atomic_migration_and_reload(self):
        initial=legacy()
        backend=Backend(encode(initial))
        store=BindingStorage(backend)
        self.assertEqual(await store.async_load(),initial)
        self.assertEqual(backend.writes,0)
        with self.assertRaises(ValueError):
            await commit_opening_migration(store,expected_revision=8)
        self.assertEqual(backend.writes,0)
        final=await commit_opening_migration(store,expected_revision=9)
        self.assertEqual(backend.writes,1)
        self.assertEqual(await BindingStorage(backend).async_load(),final)
        self.assertEqual(await commit_opening_migration(store,expected_revision=10),final)
        self.assertEqual(backend.writes,1)

    async def test_failed_or_dropped_migration_never_overwrites_original(self):
        for key in ("fail","drop"):
            initial=legacy()
            backend=Backend(encode(initial))
            setattr(backend,key,True)
            store=BindingStorage(backend)
            await store.async_load()
            with self.assertRaises(OSError):
                await commit_opening_migration(store,expected_revision=9)
            with self.assertRaises(RuntimeError):
                _=store.snapshot
            self.assertEqual(await store.async_load(),initial)
