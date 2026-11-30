import unittest
from dataclasses import replace
from test_v100_discovery_scanner import ent,dev,state,AREAS
from nexora_menu_test.discovery.scanner import scan
from nexora_menu_test.discovery.classifier import classify_inventory
from nexora_menu_test.discovery.resolver import IdentityResolver,ResolutionStatus
from nexora_menu_test.discovery.watcher import RegistryWatcher,retain_modes,structural_state_change
from nexora_menu_test.core.bindings import EntityRef

def inv(*entities,states=()):
    return scan(entities,(dev(),),AREAS,states)

class Handle:
    def __init__(self,fn):
        self.fn=fn
        self.cancelled=False
    def cancel(self):
        self.cancelled=True
    def fire(self):
        if not self.cancelled:
            self.fn()

class WatcherTests(unittest.TestCase):
    def setUp(self):
        self.current=inv(ent("light.test"),states=(state(supported_color_modes=["brightness"]),))
        self.handles=[]
        self.changes=[]
        self.removed=0
        self.fail=False
        def read():
            if self.fail:
                raise ValueError("private data")
            return self.current
        def subscribe(notify):
            self.notify=notify
            def remove():
                self.removed+=1
            return (remove,remove,remove,remove)
        def schedule(delay,fn):
            h=Handle(fn)
            self.handles.append(h)
            return h
        self.watcher=RegistryWatcher(read,subscribe,lambda a,g:self.changes.append((a,g)),schedule=schedule)

    def test_debounce_and_close(self):
        self.watcher.start()
        self.current=inv(ent("light.renamed",id="reg-light.test"))
        for _ in range(100):
            self.notify()
        self.assertEqual(len(self.handles),1)
        self.handles[0].fire()
        self.assertEqual(self.watcher.generation,2)
        self.assertEqual(len(self.changes),1)
        self.assertEqual(self.watcher.inventory.entities[0].color_modes,{"brightness"})
        self.notify()
        self.watcher.close()
        self.watcher.close()
        self.handles[-1].fire()
        self.notify()
        self.assertEqual(self.removed,4)
        self.assertEqual(len(self.changes),1)

    def test_failed_refresh_keeps_last_snapshot(self):
        original=self.watcher.start()
        self.fail=True
        self.notify()
        self.handles[-1].fire()
        self.assertEqual(self.watcher.inventory,original)
        self.assertEqual(self.watcher.last_error,"registry_refresh_failed")
        self.fail=False
        self.notify()
        self.handles[-1].fire()
        self.assertIsNone(self.watcher.last_error)
        self.assertEqual(self.watcher.generation,1)

    def test_no_state_value_refresh(self):
        old=state(status="off",brightness=5,supported_color_modes=["brightness"])
        new=state(status="on",brightness=80,supported_color_modes=["brightness"])
        self.assertFalse(structural_state_change({"old_state":old,"new_state":new}))
        self.assertFalse(structural_state_change({"old_state":old,"new_state":state(status="unavailable")}))
        self.assertTrue(structural_state_change({"old_state":old,"new_state":state(supported_color_modes=["color_temp"])}))
        self.assertTrue(structural_state_change({"old_state":None,"new_state":new}))
        self.assertTrue(structural_state_change({"old_state":old,"new_state":None}))

    def test_modes_not_inherited_by_recycled_entity(self):
        new=inv(ent("light.test",id="different"))
        self.assertIsNone(retain_modes(self.current,new).entities[0].color_modes)

    def test_stable_registry_rename_never_recycled_name(self):
        binding=classify_inventory(self.current)[0]
        renamed=inv(ent("light.renamed",id="reg-light.test"),ent("light.test",id="new"))
        resolver=IdentityResolver(renamed)
        resolution=resolver.role(binding,"light")[0]
        self.assertEqual(resolution.resolved.entity_id,"light.renamed")
        self.assertEqual(resolution.status,ResolutionStatus.TEMPORARY)
        self.assertEqual(resolver.renamed(binding).roles[0].entities[0].entity_id,"light.renamed")
        missing=IdentityResolver(inv(ent("light.test",id="new"))).role(binding,"light")[0]
        self.assertIsNone(missing.resolved)
        self.assertEqual(missing.status,ResolutionStatus.MISSING)

    def test_disabled_and_nonregistered_refs(self):
        resolver=IdentityResolver(inv(ent("light.test",disabled_by="user")))
        self.assertEqual(resolver.resolve(EntityRef("light.test","reg-light.test")).status,ResolutionStatus.DISABLED)
        self.assertIsNone(resolver.resolve(EntityRef("light.test")).resolved)
        resolver=IdentityResolver(inv(states=(state("light.yaml"),)))
        self.assertEqual(resolver.resolve(EntityRef("light.yaml")).status,ResolutionStatus.READY)
