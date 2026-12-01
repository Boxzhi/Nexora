import asyncio
import unittest
from dataclasses import replace
from unittest.mock import patch
from test_v100_binding_storage import Backend
from test_v100_provider_roles import inventory,candidates
from test_v100_discovery_scanner import ent
from nexora_menu_test.discovery import provider_roles as p
from nexora_menu_test.discovery.provider_editor import ProviderEditor,manual_proposal
from nexora_menu_test.discovery.storage import BindingStorage
from nexora_menu_test.core.bindings import BindingOrigin,BindingDisposition,EntityRef

CID="lights.living_ceiling"

class EditorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.inv=inventory(ent("light.a",id="stable",name="客厅吸顶灯",area_id="living"),
            ent("light.b",id="other",name="客厅射灯",area_id="living"))
        self.backend=Backend()
        self.legacy=()
        async def sources(i):
            preview=p.discover_provider_roles(i)
            return replace(preview,proposals=preview.proposals+self.legacy)
        self.sources=sources
        self.editor=ProviderEditor(BindingStorage(self.backend),lambda:self.inv,sources)

    async def test_manual_save_rename_and_restart(self):
        view=await self.editor.async_open()
        self.assertEqual(self.backend.writes,0)
        choice=manual_proposal(view,CID,{"light":["light.a"]})
        self.inv=inventory(ent("light.renamed",id="stable"),ent("light.a",id="new"))
        result=await self.editor.async_save(view,choice)
        b=result.active(p.GROUPS[CID].target)
        self.assertEqual(b.roles[0].entities[0].entity_id,"light.renamed")
        self.assertEqual(b.origin,BindingOrigin.MANUAL)
        restarted=ProviderEditor(BindingStorage(self.backend),lambda:self.inv,self.sources)
        self.assertEqual((await restarted.async_open()).snapshot,result)

    async def test_recycled_id_and_disabled_rejected(self):
        view=await self.editor.async_open()
        choice=manual_proposal(view,CID,{"light":["light.a"]})
        for inv in (inventory(ent("light.a",id="new")),inventory(ent("light.a",id="stable",disabled_by="user"))):
            self.inv=inv
            with self.assertRaises(ValueError):
                await self.editor.async_save(view,choice)
        self.assertEqual(self.backend.writes,0)

    async def test_candidate_and_stale_parallel_flows(self):
        view=await self.editor.async_open()
        b=candidates(view.preview,CID)[0]
        results=await asyncio.gather(self.editor.async_save(view,b),
            self.editor.async_save(view,b),return_exceptions=True)
        self.assertEqual(sum(isinstance(x,ValueError) for x in results),1)
        self.assertEqual(self.backend.writes,1)
        self.assertEqual(self.editor.storage.snapshot.active(b.target).origin,BindingOrigin.CONFIRMED)

    async def test_exclude_clear_and_restore(self):
        view=await self.editor.async_open()
        await self.editor.async_exclude(view,CID)
        current=await self.editor.async_open()
        self.assertEqual(current.snapshot.get(p.GROUPS[CID].target).disposition,BindingDisposition.EXCLUDED)
        self.assertTrue(candidates(current.preview,CID)) # candidate not active
        restarted=ProviderEditor(BindingStorage(self.backend),lambda:self.inv,self.sources)
        view=await restarted.async_open()
        self.assertEqual(view.snapshot,current.snapshot)
        await restarted.async_clear(view,CID)
        self.assertIsNone(restarted.storage.snapshot.get(p.GROUPS[CID].target))

    async def test_batch_import_preserves_existing_and_is_idempotent(self):
        view=await self.editor.async_open()
        await self.editor.async_save(view,manual_proposal(view,CID,{"light":["light.a"]}))
        self.legacy=(
            p.proposal(CID,{"light":(EntityRef("light.b","other"),)},BindingOrigin.LEGACY),
            p.proposal("home.light.living_ceiling",{"light":(EntityRef("light.a","stable"),)},BindingOrigin.LEGACY),
            p.proposal("home.family.爷爷",{},BindingOrigin.LEGACY),
            p.proposal("home.lid",{"contact":(EntityRef("sensor.missing"),)},BindingOrigin.LEGACY,options=(("invert_contact",True),)),
        )
        report=await self.editor.async_import(await self.editor.async_open())
        self.assertEqual((report.imported,report.preserved,report.unresolved),(2,1,1))
        self.assertEqual(self.backend.writes,2)
        current=await self.editor.async_open()
        self.assertEqual(current.snapshot.active(p.GROUPS[CID].target).roles[0].entities[0].entity_id,"light.a")
        self.assertEqual(current.snapshot.get(p.GROUPS["home.family.爷爷"].target).disposition,BindingDisposition.EXCLUDED)
        report=await self.editor.async_import(current)
        self.assertEqual((report.imported,report.preserved,report.unresolved),(0,3,1))
        self.assertEqual(self.backend.writes,2)

    async def test_changed_import_preview_rejected(self):
        view=await self.editor.async_open()
        self.legacy=(p.proposal(CID,{"light":(EntityRef("light.a","stable"),)},BindingOrigin.LEGACY),)
        with self.assertRaises(ValueError):
            await self.editor.async_import(view)
        self.assertEqual(self.backend.writes,0)

    async def test_duplicate_light_and_bad_options(self):
        view=await self.editor.async_open()
        await self.editor.async_save(view,manual_proposal(view,CID,{"light":["light.a"]}))
        view=await self.editor.async_open()
        with self.assertRaises(ValueError):
            await self.editor.async_save(view,manual_proposal(view,"lights.living_spot",{"light":["light.a"]}))
        for cid,opts in ((CID,{"scope":"wrong"}),("home.presence.玄关",{}),("home.lid",{"invert_contact":False})):
            with self.assertRaises(ValueError):
                manual_proposal(view,cid,{},options=opts)
        self.assertEqual(self.backend.writes,1)

    async def test_silent_write_failure_requires_reopen(self):
        view=await self.editor.async_open()
        self.backend.drop=True
        with self.assertRaises(OSError):
            await self.editor.async_exclude(view,CID)
        with self.assertRaises(RuntimeError):
            _=self.editor.storage.snapshot
        self.backend.drop=False
        fresh=await self.editor.async_open()
        self.assertEqual(fresh.snapshot.revision,0)
        await self.editor.async_exclude(fresh,CID)
        self.assertEqual(self.editor.storage.snapshot.revision,1)

    async def test_batch_conflicting_new_groups_neither_wins(self):
        ref=EntityRef("light.a","stable")
        self.legacy=tuple(p.proposal(cid,{"light":(ref,)},BindingOrigin.LEGACY) for cid in (CID,"lights.living_spot"))
        result=await self.editor.async_import(await self.editor.async_open())
        self.assertEqual((result.imported,result.unresolved),(0,2))
        self.assertEqual(self.backend.writes,0)

    async def test_unregistered_ref_cannot_promote_recycled_registry_identity(self):
        from test_v100_discovery_scanner import state
        self.inv=inventory(states=(state("light.raw"),))
        view=await self.editor.async_open()
        b=manual_proposal(view,CID,{"light":["light.raw"]})
        self.inv=inventory(ent("light.raw",id="new"))
        with self.assertRaises(ValueError):
            await self.editor.async_save(view,b)
        self.assertEqual(self.backend.writes,0)
