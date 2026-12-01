"""End-to-end discovery lifecycle with HA registry/storage boundary doubles."""
import unittest
import asyncio
from dataclasses import replace
from unittest.mock import patch
from test_v100_discovery_scanner import ent,dev,state,AREAS
from test_v100_binding_storage import Backend
from test_v100_discovery_watcher import Handle
from nexora_menu_test.discovery.scanner import scan
from nexora_menu_test.discovery.storage import BindingStorage
from nexora_menu_test.discovery.watcher import RegistryWatcher
from nexora_menu_test.discovery.coordinator import DiscoveryCoordinator
from nexora_menu_test.discovery.capabilities import Availability
from nexora_menu_test.core.bindings import BindingDisposition

def inv(eid="light.test",rid="stable",modes=("brightness",),available=True):
    return scan((ent(eid,id=rid,area_id="a",capabilities={"supported_color_modes":modes}),
                 ent("binary_sensor.contact",device_class="door")),
                (dev(),),AREAS,(state(eid),) if available else ())

class IntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.inventory=inv()
        self.backend=Backend()
        self.handles=[]
        self.unsubscribed=0
        def make(callback):
            def subscribe(notify):
                self.notify=notify
                def remove():
                    self.unsubscribed+=1
                return (remove,)
            def schedule(delay,fn):
                h=Handle(fn)
                self.handles.append(h)
                return h
            return RegistryWatcher(lambda:self.inventory,subscribe,callback,schedule=schedule)
        self.make=make
        self.coordinator=DiscoveryCoordinator(BindingStorage(self.backend),make)

    def refresh(self,inventory):
        self.inventory=inventory
        self.notify()
        self.handles[-1].fire()

    def light(self):
        return next(b for b in self.coordinator.state.bindings.bindings if b.kind=="light")

    async def test_scan_confirm_rename_exclude_restart_restore(self):
        a=await self.coordinator.async_start()
        self.assertEqual(len(a.catalog.entries),21)
        self.assertEqual(sum(e.visible for e in a.catalog.entries),20)
        self.assertEqual(self.backend.writes,0)
        light=self.light()
        b=await self.coordinator.async_confirm(light,expected_revision=0,manual=True)
        self.assertEqual(b.bindings.revision,1)
        self.refresh(inv("light.renamed",modes=("brightness",),available=False))
        c=self.coordinator.state
        self.assertGreater(c.revision,b.revision)
        self.assertEqual(self.light().roles[0].entities[0].entity_id,"light.renamed")
        self.assertEqual({e.spec.id for e in a.catalog.entries},{e.spec.id for e in c.catalog.entries})
        self.assertEqual(sum(e.availability==Availability.UNSUPPORTED for e in c.catalog.entries),1)
        await self.coordinator.async_exclude(self.light(),expected_revision=1)
        self.assertFalse(self.coordinator.state.catalog.entries)
        await self.coordinator.async_close()
        with self.assertRaises(RuntimeError):
            _=self.coordinator.state
        self.assertEqual(self.unsubscribed,1)
        self.coordinator=DiscoveryCoordinator(BindingStorage(self.backend),self.make)
        d=await self.coordinator.async_start()
        self.assertFalse(d.catalog.entries)
        self.assertEqual(d.bindings.get(light.target).disposition,BindingDisposition.EXCLUDED)
        await self.coordinator.async_clear_override(light.target,expected_revision=2)
        self.assertEqual(len(self.coordinator.state.catalog.entries),21)
        await self.coordinator.async_close()

    async def test_missing_registry_id_does_not_follow_recycled_name(self):
        await self.coordinator.async_start()
        light=self.light()
        await self.coordinator.async_confirm(light,expected_revision=0)
        self.refresh(inv("light.test",rid="new-id"))
        s=self.coordinator.state
        old_entries=[e for e in s.catalog.entries if e.spec.target==light.target]
        self.assertEqual(len(old_entries),3)
        self.assertTrue(all(e.availability==Availability.UNRESOLVED for e in old_entries))
        await self.coordinator.async_close()

    async def test_storage_failure_invalidates_view(self):
        await self.coordinator.async_start()
        light=self.light()
        self.backend.drop=True
        with self.assertRaises(OSError):
            await self.coordinator.async_exclude(light,expected_revision=0)
        with self.assertRaises(RuntimeError):
            _=self.coordinator.state
        await self.coordinator.async_close()
        self.backend.drop=False
        s=await self.coordinator.async_start()
        self.assertEqual(len(s.catalog.entries),21)
        await self.coordinator.async_close()

    async def test_invalid_manual_action_keeps_current_view(self):
        a=await self.coordinator.async_start()
        with self.assertRaises(ValueError):
            await self.coordinator.async_confirm(self.light(),expected_revision=99)
        self.assertEqual(self.coordinator.state,a)
        self.assertEqual(self.backend.writes,0)
        await self.coordinator.async_close()

    async def test_imported_legacy_purpose_reviewable_not_executable(self):
        # Exercise actual importer with its known schema extraction boundary.
        data={"family":{},"climate":{},"rooms":{},"batteries":{},"water":{},
              "curtains":{},"lock":"lock.test","lockevent":"event.test",
              "lid":"binary_sensor.contact","heater":"water_heater.test"}
        self.coordinator=DiscoveryCoordinator(BindingStorage(self.backend),self.make,
            legacy_sources={"LuxeHomeQuery":"local"})
        with patch("nexora_menu_test.discovery.legacy_import.extract",return_value=data):
            s=await self.coordinator.async_start()
            lid=next(b for b in s.bindings.bindings if b.kind=="toilet_lid")
            self.assertIsNone(s.bindings.active(lid.target))
            self.assertTrue(dict(lid.options)["invert_contact"])
            s=await self.coordinator.async_confirm(lid,expected_revision=0)
            self.assertEqual(s.bindings.active(lid.target).kind,"toilet_lid")
            self.assertEqual(len(s.catalog.entries),21)
        await self.coordinator.async_close()

    async def test_queued_confirmation_uses_fresh_registry(self):
        await self.coordinator.async_start()
        selected=self.light()
        async with self.coordinator._lock:
            task=asyncio.create_task(self.coordinator.async_confirm(selected,expected_revision=0))
            await asyncio.sleep(0)
            self.inventory=inv("light.test",rid="replacement")
            self.notify()  # Pending event has not been processed yet.
        with self.assertRaises(ValueError):
            await task
        self.assertEqual(self.backend.writes,0)
        self.assertIsNone(self.coordinator.state.bindings.get(selected.target))
        self.assertTrue(self.handles[-1].cancelled)
        await self.coordinator.async_close()

    async def test_confirmation_refreshes_renamed_registry_even_before_event(self):
        await self.coordinator.async_start()
        selected=self.light()
        self.inventory=inv("light.new_name")
        result=await self.coordinator.async_confirm(selected,expected_revision=0)
        self.assertEqual(result.bindings.active(selected.target).roles[0].entities[0].entity_id,
                         "light.new_name")
        self.assertEqual(self.backend.writes,1)
        await self.coordinator.async_close()

    async def test_optional_provider_preview_lifecycle_no_write(self):
        from types import SimpleNamespace as NS
        self.inventory=scan((ent("light.test",id="stable",name="客厅吸顶灯",area_id="a"),),
            (dev(),),(NS(id="a",name="客厅"),),(state("light.test"),))
        self.coordinator=DiscoveryCoordinator(BindingStorage(self.backend),self.make,provider_preview=True)
        s=await self.coordinator.async_start()
        b=next(x for x in s.provider_roles.proposals if x.target.id=="native:lights.living_ceiling")
        self.assertEqual(b.disposition,BindingDisposition.CANDIDATE)
        self.assertEqual(self.backend.writes,0)
        self.assertIsNone(s.bindings.get(b.target))
        self.refresh(scan((ent("light.renamed",id="stable",name="客厅吸顶灯",area_id="a"),),
            (dev(),),(NS(id="a",name="客厅"),),()))
        new=next(x for x in self.coordinator.state.provider_roles.proposals if x.target==b.target)
        self.assertEqual(new.roles[0].entities[0].entity_id,"light.renamed")
        self.assertEqual(self.backend.writes,0)
        await self.coordinator.async_close()
