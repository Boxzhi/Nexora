import asyncio
import copy
import unittest
from dataclasses import replace
from test_v100_binding_models import binding
from nexora_menu_test.core.bindings import BindingSnapshot,BindingDisposition
from nexora_menu_test.discovery.storage import encode,decode,BindingStorage

class Backend:
    def __init__(self,data=None):
        self.data=data
        self.fail=False
        self.drop=False
        self.writes=0
    async def async_load(self):
        return copy.deepcopy(self.data)
    async def async_save(self,data):
        self.writes+=1
        if self.fail:
            raise OSError("failure")
        if not self.drop:
            self.data=copy.deepcopy(data)

def sample(revision=1):
    a=binding(options=(("invert_contact",True),))
    return BindingSnapshot(revision,(a,))

class StorageTests(unittest.IsolatedAsyncioTestCase):
    async def test_round_trip(self):
        s=sample()
        self.assertEqual(decode(encode(s)),s)
        b=Backend()
        store=BindingStorage(b)
        self.assertEqual(await store.async_load(),BindingSnapshot(0))
        self.assertEqual(await store.async_commit(s,expected_revision=0),s)
        self.assertEqual(await BindingStorage(b).async_load(),s)

    async def test_excluded_binding_survives_restart(self):
        a=sample().bindings[0]
        s=BindingSnapshot(1,(replace(a,roles=(),disposition=BindingDisposition.EXCLUDED),))
        self.assertEqual(decode(encode(s)),s)

    async def test_corrupt_or_future_schema_rejected(self):
        for data in ({},{"schema":2,"revision":1,"bindings":[]},
                     {"schema":True,"revision":1,"bindings":[]},
                     {"schema":1,"revision":-1,"bindings":[]},
                     {"schema":1,"revision":0,"bindings":[{}]}):
            b=Backend(data)
            store=BindingStorage(b)
            with self.assertRaises((ValueError,TypeError)):
                await store.async_load()
            with self.assertRaises(RuntimeError):
                await store.async_commit(sample(),expected_revision=0)
            self.assertEqual(b.writes,0)

    async def test_stale_concurrent_update(self):
        b=Backend()
        s=BindingStorage(b)
        await s.async_load()
        results=await asyncio.gather(
            s.async_commit(sample(),expected_revision=0),
            s.async_commit(sample(),expected_revision=0),return_exceptions=True)
        self.assertEqual(sum(isinstance(v,ValueError) for v in results),1)
        self.assertEqual(b.writes,1)

    async def test_failed_or_silently_dropped_save_requires_reload(self):
        for key in ("fail","drop"):
            b=Backend()
            setattr(b,key,True)
            s=BindingStorage(b)
            await s.async_load()
            with self.assertRaises(OSError):
                await s.async_commit(sample(),expected_revision=0)
            with self.assertRaises(RuntimeError):
                _=s.snapshot
            self.assertEqual(await s.async_load(),BindingSnapshot(0))

    async def test_read_only_does_not_write(self):
        b=Backend()
        s=BindingStorage(b,writable=lambda:False)
        await s.async_load()
        with self.assertRaises(RuntimeError):
            await s.async_commit(sample(),expected_revision=0)
        self.assertEqual(b.writes,0)
