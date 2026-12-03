"""Dynamic Person membership and router source identity regressions."""
import unittest
from types import SimpleNamespace as NS
import test_menu
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.providers.home.presence_sources import resolve_sources
from nexora_menu_test.providers.home.presence_history import GAP

class DynamicPresenceSourcesTests(unittest.TestCase):
    def setUp(self):
        self.rows={}
        self.platforms={}
        self.person=self.ref("person.member")
        self.a=self.ref("device_tracker.a")
        self.b=self.ref("device_tracker.b")
        self.gps=self.ref("device_tracker.gps")
        self.put(self.a,"home",source_type="router")
        self.put(self.b,"not_home",source_type="router")
        self.put(self.gps,"home",source_type="gps")

    def ref(self,eid):
        return EntityRef(eid,"reg:"+eid)
    def put(self,ref,state,**attrs):
        self.rows[ref.identity]=NS(ref=ref,state=state,attributes=attrs)
    def members(self,*refs):
        self.put(self.person,"home",device_trackers=tuple(r.entity_id for r in refs))
    def resolve(self,refs=None,known=()):
        return resolve_sources((self.person,) if refs is None else refs,
                lambda ref:self.rows.get(ref.identity),self.ref,
                lambda ref:self.platforms.get(ref.identity),known)

    def test_dynamic_add_remove_and_gps(self):
        self.members(self.b,self.gps)
        first=self.resolve()
        self.assertEqual(first.live,"not_home")
        self.members(self.a,self.b,self.gps)
        second=self.resolve()
        self.assertEqual(second.live,"home")
        self.assertNotEqual(first.key,second.key)
        self.members(self.b,self.gps)
        self.assertEqual(self.resolve().key,first.key)

    def test_unavailable_router_keeps_registry_source(self):
        self.members(self.a,self.b,self.gps)
        self.put(self.a,"unavailable")
        self.platforms[self.a.identity]="miwifi"
        out=self.resolve()
        self.assertEqual(len(out.trackers),2)
        self.assertEqual(out.live,GAP)
        self.assertFalse(out.unresolved)

    def test_known_router_identity_not_entity_name(self):
        self.members(self.a,self.b)
        self.put(self.a,"unavailable")
        self.assertTrue(self.resolve().unresolved)
        out=self.resolve(known=(self.a.identity,))
        self.assertFalse(out.unresolved)
        self.assertEqual(out.live,GAP)

    def test_explicit_gps_overrides_prior_source(self):
        self.members(self.a,self.b)
        self.put(self.a,"home",source_type="gps")
        self.platforms[self.a.identity]="miwifi"
        self.assertEqual(self.resolve(known=(self.a.identity,)).trackers,(self.b,))

    def test_person_state_is_not_wifi(self):
        self.members(self.gps)
        out=self.resolve()
        self.assertTrue(out.configured)
        self.assertEqual(out.live,GAP)
        self.assertFalse(out.trackers)

    def test_unavailable_person_membership_not_cached(self):
        self.put(self.person,"unavailable")
        out=self.resolve()
        self.assertTrue(out.unresolved)
        self.assertEqual(out.live,GAP)

    def test_direct_legacy_and_person_authority(self):
        self.members(self.b)
        self.assertEqual(self.resolve((self.a,)).live,"home")
        self.assertEqual(self.resolve((self.person,self.a)).live,"not_home")

    def test_missing_refs_and_unknown_source(self):
        self.members(self.a,self.b)
        del self.rows[self.b.identity]
        out=self.resolve()
        self.assertTrue(out.unresolved)
        self.assertEqual(out.live,"home")
        self.assertFalse(self.resolve(()).configured)
        self.assertTrue(self.resolve((None,)).unresolved)

    def test_invalid_membership_and_limit(self):
        self.put(self.person,"home",device_trackers=["sensor.invalid"])
        self.assertTrue(self.resolve().unresolved)
        self.put(self.person,"home",device_trackers=[f"device_tracker.x{i}" for i in range(33)])
        self.assertTrue(self.resolve().unresolved)
        self.assertFalse(self.resolve().trackers)
