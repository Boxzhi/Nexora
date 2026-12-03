import asyncio
import unittest
from dataclasses import replace
from unittest.mock import patch
from test_v100_binding_storage import Backend
from test_v100_provider_roles import inventory,candidates
from test_v100_discovery_scanner import ent
from nexora_menu_test.discovery import provider_roles as p
from nexora_menu_test.discovery.provider_editor import ProviderEditor,manual_proposal,plan_discovery,import_details,ImportPreviewChanged
from nexora_menu_test.discovery.storage import BindingStorage
from nexora_menu_test.core.bindings import BindingOrigin,BindingDisposition,EntityRef

CID="lights.living_ceiling"

class EditorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.inv=inventory(ent("light.a",id="stable",name="客厅吸顶灯",area_id="living"),
            ent("light.b",id="other",name="客厅射灯",area_id="living"))
        self.backend=Backend()
        self.synthetic=None
        async def sources(i):
            preview=p.discover_provider_roles(i)
            return preview if self.synthetic is None else replace(preview,proposals=self.synthetic)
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

    async def test_batch_discovery_preserves_existing_and_is_idempotent(self):
        view=await self.editor.async_open()
        await self.editor.async_save(view,manual_proposal(view,CID,{"light":["light.a"]}))
        await self.editor.async_exclude(await self.editor.async_open(),"home.family.爷爷")
        self.synthetic=(
            p.proposal(CID,{"light":(EntityRef("light.b","other"),)},BindingOrigin.ADAPTER),
            p.proposal("home.light.living_ceiling",{"light":(EntityRef("light.a","stable"),)},BindingOrigin.ADAPTER),
            p.proposal("home.lid",{"contact":(EntityRef("sensor.missing"),)},BindingOrigin.ADAPTER,options=(("invert_contact",True),)),
        )
        report=await self.editor.async_confirm_discovery(await self.editor.async_open())
        self.assertEqual((report.imported,report.preserved,report.unresolved),(1,1,1))
        self.assertEqual(self.backend.writes,3)
        current=await self.editor.async_open()
        self.assertEqual(current.snapshot.active(p.GROUPS[CID].target).roles[0].entities[0].entity_id,"light.a")
        self.assertEqual(current.snapshot.get(p.GROUPS["home.family.爷爷"].target).disposition,BindingDisposition.EXCLUDED)
        report=await self.editor.async_confirm_discovery(current)
        self.assertEqual((report.imported,report.preserved,report.unresolved),(0,2,1))
        self.assertEqual(self.backend.writes,3)

    async def test_changed_discovery_preview_rejected(self):
        view=await self.editor.async_open()
        self.synthetic=(p.proposal(CID,{"light":(EntityRef("light.a","stable"),)},BindingOrigin.ADAPTER),)
        with self.assertRaises(ValueError):
            await self.editor.async_confirm_discovery(view)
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
        self.synthetic=tuple(p.proposal(cid,{"light":(ref,)},BindingOrigin.ADAPTER) for cid in (CID,"lights.living_spot"))
        result=await self.editor.async_confirm_discovery(await self.editor.async_open())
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

    async def test_discovery_preview_matches_commit_and_explains_skips(self):
        self.inv=inventory(ent("light.a",id="stable"),ent("light.b",id="other",disabled_by="user"),
                           ent("light.c",id="temp"))
        self.synthetic=(
            p.proposal(CID,{"light":(EntityRef("light.a","stable"),)},BindingOrigin.ADAPTER),
            p.proposal("lights.living_spot",{"light":(EntityRef("light.b","other"),)},BindingOrigin.ADAPTER),
            p.proposal("home.lid",{"contact":(EntityRef("sensor.missing"),)},BindingOrigin.ADAPTER,options=(("invert_contact",True),)),
            p.proposal("home.light.living_ceiling",{"light":(EntityRef("light.c","temp"),)},BindingOrigin.ADAPTER),
        )
        view=await self.editor.async_open()
        preview=plan_discovery(view)[1]
        self.assertEqual((preview.imported,preview.preserved,preview.unresolved),(2,0,2))
        self.assertEqual(self.backend.writes,0)
        details=import_details(preview)
        self.assertIn("lights.living_spot: disabled_entity light light.b",details)
        self.assertIn("home.lid: missing_entity contact sensor.missing",details)
        self.assertEqual(await self.editor.async_confirm_discovery(view),preview)
        view=await self.editor.async_open()
        report=plan_discovery(view)[1]
        self.assertEqual((report.imported,report.preserved,report.unresolved),(0,2,2))
        self.assertEqual(await self.editor.async_confirm_discovery(view),report)
        self.assertEqual(self.backend.writes,1)

    async def test_validation_change_rejects_unreviewed_discovery(self):
        self.synthetic=(p.proposal(CID,{"light":(EntityRef("light.a","stable"),)},BindingOrigin.ADAPTER),)
        view=await self.editor.async_open()
        self.assertEqual(plan_discovery(view)[1].imported,1)
        self.inv=inventory(ent("light.a",id="stable",disabled_by="user"))
        with self.assertRaises(ImportPreviewChanged):
            await self.editor.async_confirm_discovery(view)
        self.assertEqual(self.backend.writes,0)
        fresh=await self.editor.async_open()
        self.assertEqual(plan_discovery(fresh)[1].unresolved,1)
        self.assertEqual(await self.editor.async_confirm_discovery(fresh),plan_discovery(fresh)[1])
        self.assertEqual(self.backend.writes,0)
        self.inv=inventory(ent("light.a",id="stable"))
        with self.assertRaises(ImportPreviewChanged):
            await self.editor.async_confirm_discovery(fresh)
        self.assertEqual(self.backend.writes,0)
        updated=await self.editor.async_open()
        self.assertEqual((await self.editor.async_confirm_discovery(updated)).imported,1)

    async def test_discovery_conflict_reasons_preserve_existing(self):
        view=await self.editor.async_open()
        await self.editor.async_save(view,manual_proposal(view,CID,{"light":["light.a"]}))
        a=EntityRef("light.a","stable")
        b=EntityRef("light.b","other")
        self.synthetic=(
            p.proposal("lights.living_spot",{"light":(a,)},BindingOrigin.ADAPTER),
            p.proposal("lights.living_strip",{"light":(b,)},BindingOrigin.ADAPTER),
            p.proposal("lights.dining_fan",{"light":(b,)},BindingOrigin.ADAPTER),
        )
        view=await self.editor.async_open()
        report=plan_discovery(view)[1]
        self.assertEqual((report.imported,report.unresolved),(0,3))
        self.assertEqual({x.group:x.issues[0].code for x in report.details},
                         {"lights.living_spot":"conflict_saved","lights.living_strip":"conflict_candidates",
                          "lights.dining_fan":"conflict_candidates"})
        self.assertEqual(await self.editor.async_confirm_discovery(view),report)
        self.assertEqual(self.backend.writes,1)

    async def test_rc_reopening_existing_snapshot_never_retires_history_roles(self):
        from nexora_menu_test.core.bindings import BindingSnapshot
        from nexora_menu_test.discovery.storage import encode
        def active(cid,roles):
            return replace(p.proposal(cid,roles,BindingOrigin.CONFIRMED),disposition=BindingDisposition.ACTIVE)
        cache=EntityRef("sensor.luxe_utility_electricity_jinghuafu","old-cache")
        balance=EntityRef("sensor.balance","balance")
        a=active("utility.e.j",{"balance":(balance,),"history":(cache,)})
        b=active("utility.e.l",{"balance":(EntityRef("sensor.balance2"),),"history":(EntityRef("sensor.custom_cache"),)})
        excluded=replace(p.proposal("home.family.爷爷",{},BindingOrigin.MANUAL),disposition=BindingDisposition.EXCLUDED)
        snapshot=BindingSnapshot(4,(a,b,excluded))
        self.backend.data=encode(snapshot)
        view=await self.editor.async_open()
        self.assertEqual(view.snapshot,snapshot)
        self.assertFalse(hasattr(self.editor,"async_retire_history"))
        restarted=ProviderEditor(BindingStorage(self.backend),lambda:self.inv,self.sources)
        self.assertEqual((await restarted.async_open()).snapshot,snapshot)
        self.assertEqual(self.backend.writes,0)

    async def test_rc_legacy_proposals_cannot_be_confirmed_or_saved(self):
        self.synthetic=(p.proposal(CID,{"light":(EntityRef("light.a","stable"),)},BindingOrigin.LEGACY),)
        view=await self.editor.async_open()
        self.assertEqual(plan_discovery(view)[1].imported,0)
        self.assertFalse(hasattr(self.editor,"async_import"))
        with self.assertRaises(ValueError):
            await self.editor.async_save(view,self.synthetic[0])
        self.assertEqual((await self.editor.async_confirm_discovery(view)).imported,0)
        self.assertEqual(self.backend.writes,0)

    async def test_beta_discovery_batch_empty_install_confirm_and_restart(self):
        from nexora_menu_test.discovery.provider_editor import plan_discovery
        view=await self.editor.async_open()
        self.assertEqual(view.snapshot.revision,0)
        selected,report=plan_discovery(view)
        self.assertGreater(report.imported,0)
        self.assertEqual(self.backend.writes,0)
        result=await self.editor.async_confirm_discovery(view)
        self.assertEqual(result,report)
        self.assertEqual(self.backend.writes,1)
        restarted=ProviderEditor(BindingStorage(self.backend),lambda:self.inv,self.sources)
        new=await restarted.async_open()
        self.assertEqual(new.snapshot.bindings,selected)
        self.assertEqual(new.snapshot.revision,1)
        self.assertEqual(plan_discovery(new)[1].imported,0)
        await restarted.async_confirm_discovery(new)
        self.assertEqual(self.backend.writes,1)

    async def test_beta_discovery_batch_preserves_decisions_and_rejects_ambiguity(self):
        from nexora_menu_test.discovery.provider_editor import plan_discovery
        await self.editor.async_exclude(await self.editor.async_open(),CID)
        self.inv=inventory(ent("light.a",id="stable",name="客厅吸顶灯",area_id="living"),
                           ent("light.b",id="other",name="客厅射灯",area_id="living"),
                           ent("light.c",id="third",name="客厅射灯",area_id="living"))
        view=await self.editor.async_open()
        selected,report=plan_discovery(view)
        self.assertGreater(report.preserved,0)
        self.assertGreater(report.unresolved,0)
        await self.editor.async_confirm_discovery(view)
        snapshot=self.editor.storage.snapshot
        self.assertEqual(snapshot.get(p.GROUPS[CID].target).disposition,BindingDisposition.EXCLUDED)
        self.assertIsNone(snapshot.get(p.GROUPS["lights.living_spot"].target))
        self.assertIsNone(snapshot.get(p.GROUPS["home.light.living_spot"].target))
        self.assertEqual(snapshot.bindings,selected)

    async def test_beta_discovery_batch_rejects_changed_preview(self):
        view=await self.editor.async_open()
        self.inv=inventory(ent("light.a",id="stable",name="客厅吸顶灯",area_id="living"),
                           ent("light.b",id="other",name="客厅吸顶灯",area_id="living"))
        with self.assertRaises(ImportPreviewChanged):
            await self.editor.async_confirm_discovery(view)
        self.assertEqual(self.backend.writes,0)

    async def test_rc1_closed_editor_rejects_old_views_after_reopen_even_at_same_revision(self):
        view=await self.editor.async_open()
        choice=manual_proposal(view,CID,{"light":["light.a"]})
        await self.editor.async_profiles()
        self.assertIsNotNone(self.editor._profiles)
        await self.editor.async_close()
        self.assertIsNone(self.editor._profiles)
        for call in (self.editor.async_open,self.editor.async_profiles,
                     lambda:self.editor.async_save(view,choice)):
            with self.assertRaises(RuntimeError):
                await call()
        restarted=ProviderEditor(BindingStorage(self.backend),lambda:self.inv,self.sources)
        fresh=await restarted.async_open()
        self.assertEqual(fresh.snapshot,view.snapshot)
        for call in (lambda:restarted.async_save(view,choice),
                     lambda:restarted.async_exclude(view,CID),
                     lambda:restarted.async_clear(view,CID),
                     lambda:restarted.async_confirm_discovery(view)):
            with self.assertRaises(ValueError):
                await call()
        self.assertEqual(self.backend.writes,0)
        await restarted.async_save(fresh,manual_proposal(fresh,CID,{"light":["light.a"]}))
        self.assertEqual(self.backend.writes,1)

    async def test_rc1_close_waits_for_admitted_write_but_rejects_queued_work(self):
        view=await self.editor.async_open()
        started=asyncio.Event()
        release=asyncio.Event()
        original=self.backend.async_save
        async def blocked(data):
            started.set()
            await release.wait()
            await original(data)
        self.backend.async_save=blocked
        pending=asyncio.create_task(self.editor.async_save(view,manual_proposal(view,CID,{"light":["light.a"]})))
        await asyncio.wait_for(started.wait(),5)
        queued=asyncio.create_task(self.editor.async_exclude(view,CID))
        closing=asyncio.create_task(self.editor.async_close())
        await asyncio.sleep(0)
        self.assertFalse(closing.done())
        self.assertEqual(self.backend.writes,0)
        release.set()
        saved=await asyncio.wait_for(pending,5)
        await asyncio.wait_for(closing,5)
        with self.assertRaises(RuntimeError):
            await queued
        self.assertEqual(self.backend.writes,1)
        restarted=ProviderEditor(BindingStorage(self.backend),lambda:self.inv,self.sources)
        self.assertEqual((await restarted.async_open()).snapshot,saved)

    async def test_rc1_close_discards_inflight_discovery_before_commit(self):
        view=await self.editor.async_open()
        started=asyncio.Event()
        release=asyncio.Event()
        async def blocked(inv):
            started.set()
            await release.wait()
            return await self.sources(inv)
        self.editor._sources=blocked
        pending=asyncio.create_task(self.editor.async_confirm_discovery(view))
        await asyncio.wait_for(started.wait(),5)
        closing=asyncio.create_task(self.editor.async_close())
        await asyncio.sleep(0)
        release.set()
        with self.assertRaises(RuntimeError):
            await asyncio.wait_for(pending,5)
        await asyncio.wait_for(closing,5)
        self.assertEqual(self.backend.writes,0)
