"""First-load migration, persistence and device lifecycle in production-mode editor."""
import unittest
from dataclasses import replace
from test_v100_binding_storage import Backend
from test_v110_opening_storage import legacy
from test_v100_provider_roles import inventory
from test_v100_discovery_scanner import ent,state
from test_v100_home_foundation import Reader
from nexora_menu_test.discovery.provider_editor import ProviderEditor
from nexora_menu_test.discovery.provider_roles import discover_provider_roles
from nexora_menu_test.discovery.storage import BindingStorage,encode
from nexora_menu_test.discovery.openings import OpeningKind,opening_choices
from nexora_menu_test.providers.home.contract import Request
from nexora_menu_test.providers.home.provider import evaluate,evaluate_overview
from nexora_menu_test.core.bindings import BindingDisposition,BindingSnapshot

class OpeningLifecycle(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.backend=Backend(encode(legacy()))
        self.inventory=inventory(ent("cover.a",id="a",name="遮光帘",device_class="curtain"),
            ent("sensor.lid",id="b",name="马桶盖"),ent("event.lid",id="c"),
            ent("sensor.balance",id="d"),states=(state("cover.a","open"),state("sensor.lid","开着")))
        async def sources(i):
            return discover_provider_roles(i)
        self.sources=sources
        self.editor=self.make_editor()

    def make_editor(self):
        return ProviderEditor(BindingStorage(self.backend),lambda:self.inventory,self.sources,dynamic_openings=True)

    async def test_first_load_restart_rename_and_missing(self):
        p=await self.editor.async_profiles()
        self.assertEqual(p.revision,10)
        self.assertEqual(self.backend.writes,1)
        self.assertEqual(self.editor.storage.snapshot.bindings[2:],legacy().bindings[2:])
        await self.editor.async_close()
        self.editor=self.make_editor()
        view=await self.editor.async_open()
        self.assertEqual(self.backend.writes,1)
        b=view.snapshot.bindings[0]
        self.inventory=inventory(ent("cover.renamed",id="a",device_class="curtain"),
            ent("cover.a",id="replacement",device_class="curtain"),states=(state("cover.renamed","open"),))
        p=await self.editor.async_profiles()
        self.assertEqual(p.home.data["openings"][b.target.id]["cover"],"cover.renamed")
        reader=Reader()
        reader.values={"cover.renamed":("open",{"current_position":100}),"cover.a":("closed",{})}
        out=await evaluate(Request("opening_state",b.target.id),p.home,reader)
        self.assertEqual(out.speech,"遮光帘：已打开")
        self.assertEqual([r.entity_id for r in reader.calls[-1][0]],["cover.renamed"])
        self.inventory=inventory(ent("cover.a",id="replacement",device_class="curtain"))
        p=await self.editor.async_profiles()
        out=await evaluate(Request("opening_state",b.target.id),p.home,reader)
        self.assertEqual(out.speech,"遮光帘：状态未知")
        self.assertEqual(reader.calls[-1][0],())
        self.assertEqual(self.backend.writes,1)

    async def test_exclude_restore_retains_paired_lid_event(self):
        view=await self.editor.async_open()
        b=view.snapshot.bindings[1]
        await self.editor.async_opening_decision(view,OpeningKind.CONTACT,b.target.id,"exclude")
        view=await self.editor.async_open()
        excluded=view.snapshot.get(b.target)
        self.assertEqual(excluded.disposition,BindingDisposition.EXCLUDED)
        self.assertEqual(len(excluded.excluded_refs),2)
        self.assertEqual(dict(excluded.options)["event_strategy"],"legacy_lid")
        await self.editor.async_close()
        self.editor=self.make_editor()
        view=await self.editor.async_open()
        await self.editor.async_opening_decision(view,OpeningKind.CONTACT,b.target.id,"restore")
        self.assertEqual(self.editor.storage.snapshot.get(b.target),b)
        self.assertEqual(self.backend.writes,3)

    async def test_empty_production_overview_no_phantom_openings(self):
        self.backend.data=encode(BindingSnapshot(0))
        p=await self.editor.async_profiles()
        reader=Reader()
        result=await evaluate_overview(Request("overview","all"),p.home,reader,p.appliances)
        self.assertNotIn("🪟 开合状态",result.speech)
        self.assertNotIn("马桶盖：",result.speech)
        self.assertEqual(self.backend.writes,0)

    async def test_migration_io_failure_retries_from_disk(self):
        self.backend.fail=True
        with self.assertRaises(OSError):
            await self.editor.async_profiles()
        self.assertEqual(self.backend.data,encode(legacy()))
        self.backend.fail=False
        p=await self.editor.async_profiles()
        self.assertEqual(p.revision,10)
        self.assertEqual(self.backend.writes,2)
