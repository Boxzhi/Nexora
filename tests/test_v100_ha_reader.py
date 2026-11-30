import unittest
from types import SimpleNamespace as NS
from datetime import datetime,timezone
import test_menu
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.data_access.ha_reader import HAEntityReader

STAMP=datetime(2026,11,30,tzinfo=timezone.utc)
def entry(eid,rid="stable",disabled=None):
    return NS(entity_id=eid,id=rid,disabled_by=disabled)
def state(eid,**attrs):
    return NS(entity_id=eid,state="on",attributes=attrs,last_updated=STAMP)
class Registry:
    def __init__(self,*entries):
        self.entries=entries
    def async_get(self,key):
        return next((e for e in self.entries if key in (e.id,e.entity_id)),None)

class ReaderTests(unittest.IsolatedAsyncioTestCase):
    async def test_renamed_registry_reference(self):
        new=entry("light.renamed")
        r=HAEntityReader({"light.renamed":state("light.renamed",brightness=128),
                          "light.old":state("light.old",brightness=255)},Registry(new,entry("light.old","different")))
        s=await r.async_read(EntityRef("light.old","stable"))
        self.assertEqual(s.ref.entity_id,"light.renamed")
        self.assertEqual(s.value("brightness"),128)
        self.assertEqual(s.last_updated,STAMP)
    async def test_recycled_disabled_or_cross_domain_never_read(self):
        for e in (entry("light.old","different"),entry("light.old",disabled="user"),entry("switch.old")):
            r=HAEntityReader({"light.old":state("light.old")},Registry(e))
            self.assertIsNone(await r.async_read(EntityRef("light.old","stable")))
    async def test_batch_preserves_missing_positions_and_selects_attributes(self):
        r=HAEntityReader({"light.a":state("light.a",brightness=0,secret="private")},Registry())
        rows=await r.async_read_selected((EntityRef("light.a"),EntityRef("light.b")),frozenset({"brightness"}))
        self.assertEqual(dict(rows[0].attributes),{"brightness":0})
        self.assertIsNone(rows[1])
    async def test_unregistered_reference_not_rebound_to_registered(self):
        r=HAEntityReader({"light.a":state("light.a")},Registry(entry("light.a")))
        self.assertIsNone(await r.async_read(EntityRef("light.a")))
