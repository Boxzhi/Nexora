import asyncio
import unittest
from dataclasses import replace
from unittest.mock import patch
from test_v100_binding_storage import Backend
from test_v100_provider_roles import inventory,candidates
from test_v100_discovery_scanner import ent
from nexora_menu_test.discovery import provider_roles as p
from nexora_menu_test.discovery.provider_editor import ProviderEditor,manual_proposal,preview_import,import_details,ImportPreviewChanged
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

    async def test_alpha7_import_preview_matches_commit_and_explains_skips(self):
        self.inv=inventory(ent("light.a",id="stable"),ent("light.b",id="other",disabled_by="user"),
                           ent("light.c",id="temp"))
        self.legacy=(
            p.proposal(CID,{"light":(EntityRef("light.a","stable"),)},BindingOrigin.LEGACY),
            p.proposal("lights.living_spot",{"light":(EntityRef("light.b","other"),)},BindingOrigin.LEGACY),
            p.proposal("home.lid",{"contact":(EntityRef("sensor.missing"),)},BindingOrigin.LEGACY,options=(("invert_contact",True),)),
            p.proposal("home.family.爷爷",{},BindingOrigin.LEGACY),
            p.proposal("home.light.living_ceiling",{"light":(EntityRef("light.c","temp"),)},BindingOrigin.LEGACY),
        )
        view=await self.editor.async_open()
        preview=preview_import(view)
        self.assertEqual((preview.imported,preview.preserved,preview.unresolved),(3,0,2))
        self.assertEqual(self.backend.writes,0)
        details=import_details(preview)
        self.assertIn("lights.living_spot: disabled_entity light light.b",details)
        self.assertIn("home.lid: missing_entity contact sensor.missing",details)
        self.assertEqual(await self.editor.async_import(view),preview)
        view=await self.editor.async_open()
        report=preview_import(view)
        self.assertEqual((report.imported,report.preserved,report.unresolved),(0,3,2))
        self.assertEqual(await self.editor.async_import(view),report)
        self.assertEqual(self.backend.writes,1)

    async def test_alpha7_validation_change_rejects_unreviewed_import(self):
        self.legacy=(p.proposal(CID,{"light":(EntityRef("light.a","stable"),)},BindingOrigin.LEGACY),)
        view=await self.editor.async_open()
        self.assertEqual(preview_import(view).imported,1)
        self.inv=inventory(ent("light.a",id="stable",disabled_by="user"))
        with self.assertRaises(ImportPreviewChanged):
            await self.editor.async_import(view)
        self.assertEqual(self.backend.writes,0)
        fresh=await self.editor.async_open()
        self.assertEqual(preview_import(fresh).unresolved,1)
        self.assertEqual(await self.editor.async_import(fresh),preview_import(fresh))
        self.assertEqual(self.backend.writes,0)
        self.inv=inventory(ent("light.a",id="stable"))
        with self.assertRaises(ImportPreviewChanged):
            await self.editor.async_import(fresh)
        self.assertEqual(self.backend.writes,0)
        updated=await self.editor.async_open()
        self.assertEqual((await self.editor.async_import(updated)).imported,1)

    async def test_alpha7_preview_conflict_reasons_preserve_existing(self):
        view=await self.editor.async_open()
        await self.editor.async_save(view,manual_proposal(view,CID,{"light":["light.a"]}))
        a=EntityRef("light.a","stable")
        b=EntityRef("light.b","other")
        self.legacy=(
            p.proposal("lights.living_spot",{"light":(a,)},BindingOrigin.LEGACY),
            p.proposal("lights.living_strip",{"light":(b,)},BindingOrigin.LEGACY),
            p.proposal("lights.dining_fan",{"light":(b,)},BindingOrigin.LEGACY),
        )
        view=await self.editor.async_open()
        report=preview_import(view)
        self.assertEqual((report.imported,report.unresolved),(0,3))
        self.assertEqual({x.group:x.issues[0].code for x in report.details},
                         {"lights.living_spot":"conflict_saved","lights.living_strip":"conflict_candidates",
                          "lights.dining_fan":"conflict_candidates"})
        self.assertEqual(await self.editor.async_import(view),report)
        self.assertEqual(self.backend.writes,1)

    async def test_alpha9_retire_only_known_cache_and_preserve_other_bindings(self):
        from nexora_menu_test.discovery.provider_editor import plan_retire_history
        from nexora_menu_test.core.bindings import BindingSnapshot
        from nexora_menu_test.discovery.storage import encode
        def active(cid,roles):
            return replace(p.proposal(cid,roles,BindingOrigin.CONFIRMED),disposition=BindingDisposition.ACTIVE)
        cache=EntityRef("sensor.luxe_utility_electricity_jinghuafu","old-cache")
        balance=EntityRef("sensor.balance","balance")
        a=active("utility.e.j",{"balance":(balance,),"history":(cache,)})
        b=active("utility.e.l",{"balance":(EntityRef("sensor.balance2"),),"history":(EntityRef("sensor.custom_cache"),)})
        c=active("utility.g",{"history":(EntityRef("sensor.luxe_utility_gas_history"),)})
        excluded=replace(p.proposal("home.family.爷爷",{},BindingOrigin.MANUAL),disposition=BindingDisposition.EXCLUDED)
        snapshot=BindingSnapshot(4,(a,b,c,excluded))
        self.backend.data=encode(snapshot)
        view=await self.editor.async_open()
        roles={"h.j","h.l","h.g"}
        selected,reviewed=plan_retire_history(view.snapshot,roles)
        self.assertEqual(len(reviewed),1)
        self.assertEqual(selected[0],replace(a,roles=tuple(r for r in a.roles if r.role!="history")))
        self.assertEqual(selected[1:],(b,c,excluded))
        self.assertEqual(self.backend.writes,0)
        with self.assertRaises(ValueError):
            await self.editor.async_retire_history(view,set(),reviewed)
        self.assertEqual(self.backend.writes,0)
        result=await self.editor.async_retire_history(view,roles,reviewed)
        self.assertEqual(result,BindingSnapshot(5,selected))
        self.assertEqual(self.backend.writes,1)
        self.assertEqual(plan_retire_history(result,roles)[1],())
        with self.assertRaises(ValueError):
            await self.editor.async_retire_history(view,roles,reviewed)
        self.assertEqual(self.backend.writes,1)

    async def test_beta_migration_preview_is_explicit_and_does_not_write(self):
        calls=[]
        async def normal(inv):
            calls.append("normal")
            return p.discover_provider_roles(inv)
        async def migration(inv):
            calls.append("migration")
            return replace(p.discover_provider_roles(inv),proposals=(
                p.proposal(CID,{"light":(EntityRef("light.a","stable"),)},BindingOrigin.LEGACY),))
        editor=ProviderEditor(BindingStorage(self.backend),lambda:self.inv,normal,migration_sources=migration)
        view=await editor.async_open()
        self.assertEqual(calls,["normal"])
        self.assertFalse(any(b.origin==BindingOrigin.LEGACY for b in view.preview.proposals))
        reviewed=await editor.async_open(include_legacy=True)
        self.assertEqual(calls,["normal","migration"])
        self.assertEqual(self.backend.writes,0)
        result=await editor.async_import(reviewed)
        self.assertEqual(result.imported,1)
        self.assertEqual(calls,["normal","migration","migration"])
        self.assertEqual(self.backend.writes,1)
        self.assertEqual((await editor.async_open()).snapshot.revision,1)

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
