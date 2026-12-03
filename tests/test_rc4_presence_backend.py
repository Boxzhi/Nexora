"""Recorder decoding, bounded read and runtime continuity contracts."""
import asyncio
import unittest
from datetime import datetime,timezone
from types import MappingProxyType
import test_menu
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.providers.home.presence_sources import Sources
from nexora_menu_test.providers.home.presence_history import GAP
from nexora_menu_test.providers.home.presence_backend import (
    PresenceBackend,decode_history,RETENTION,MAX_ROWS,
)

A=EntityRef("device_tracker.a","reg-a")
B=EntityRef("device_tracker.b","reg-b")
P=EntityRef("person.member","reg-person")
NOW=1800000000.0

def now(delta=0):
    return datetime.fromtimestamp(NOW+delta,timezone.utc)

class FakeReader:
    def __init__(self):
        self.source=Sources((P,),(A,),("not_home",),False,True)
    def family_sources(self,refs,known=()):
        return self.source if refs else Sources()

class RecorderDecodeTests(unittest.TestCase):
    def test_compressed_and_initial_anchor(self):
        result=decode_history({A.entity_id:[{"s":"home","lc":5,"lu":10},
                     {"s":"not_home","lu":12},{"s":"unavailable","lu":15}]},
                     (A.entity_id,B.entity_id),10,20)
        self.assertEqual(result[A.entity_id],((10,"home"),(12,"not_home"),(15,GAP)))
        self.assertEqual(result[B.entity_id],())
        self.assertIsInstance(result,MappingProxyType)

    def test_reject_scope_count_and_invalid_observation(self):
        for raw in ({B.entity_id:[]},{A.entity_id:[{"s":"home","lu":15}]*(MAX_ROWS+1)},
                    {A.entity_id:[{"s":"home","lu":float("nan")}]},
                    {A.entity_id:[{"s":"home","lu":21}]},
                    {A.entity_id:[{"s":"home","lu":10},{"s":"home","lu":5}]}):
            with self.subTest(raw_type=type(raw).__name__),self.assertRaises(ValueError):
                decode_history(raw,(A.entity_id,),10,20)

class BackendTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.reader=FakeReader()
        self.calls=[]
        self.members={"member":(P,),"unbound":()}
        self.rows={A.entity_id:((NOW-200,"home"),(NOW-100,"not_home"))}
        self.backend=PresenceBackend(self.job,timeout=.05)

    async def job(self,ids,start,end):
        self.calls.append((ids,start,end))
        return self.rows

    async def query(self,delta=0,revision=1):
        return await self.backend.snapshot(self.reader,self.members,now(delta),revision)

    async def test_one_batch_and_verified_time(self):
        result=await self.query()
        self.assertEqual(self.calls,[((A.entity_id,),NOW-RETENTION,NOW)])
        self.assertEqual(result["member"].presence.changed_at,NOW-100)
        self.assertFalse(result["member"].presence.stale)
        self.assertFalse(result["unbound"].configured)

    async def test_recovery_uses_history_without_fabricating_new_event(self):
        self.reader.source=Sources((P,),(A,),(GAP,),False,True)
        self.rows={A.entity_id:((NOW-200,"home"),(NOW-100,"not_home"),(NOW-10,GAP))}
        p=(await self.query())["member"].presence
        self.assertEqual((p.state,p.changed_at,p.confirmed_until,p.stale),("not_home",NOW-100,NOW-10,True))

    async def test_failure_uses_memory_then_expires(self):
        await self.query()
        async def fail(*args):
            raise RuntimeError("private")
        self.backend._job=fail
        self.reader.source=Sources((P,),(A,),(GAP,),False,True)
        p=(await self.query(10))["member"].presence
        self.assertEqual((p.state,p.changed_at,p.stale),("not_home",NOW-100,True))
        self.assertEqual((await self.query(RETENTION+1))["member"].presence.state,GAP)

    async def test_current_live_wins_over_history(self):
        self.reader.source=Sources((P,),(A,),("home",),False,True)
        p=(await self.query())["member"].presence
        self.assertEqual(p.state,"home")
        self.assertIsNone(p.changed_at)
        self.assertFalse(p.stale)

    async def test_history_lag_does_not_undo_observed_live(self):
        self.reader.source=Sources((P,),(A,),("home",),False,True)
        await self.query()
        self.reader.source=Sources((P,),(A,),(GAP,),False,True)
        p=(await self.query(1))["member"].presence
        self.assertEqual(p.state,"home")
        self.assertTrue(p.stale)
        self.assertIsNone(p.changed_at)

    async def test_new_binding_and_revision_clear_memory(self):
        await self.query()
        self.rows={}
        self.reader.source=Sources((P,),(B,),(GAP,),False,True)
        self.assertEqual((await self.query(1))["member"].presence.state,GAP)
        self.reader.source=Sources((P,),(A,),(GAP,),False,True)
        self.assertEqual((await self.query(2))["member"].presence.state,GAP)
        self.reader.source=Sources((P,),(A,),("home",),False,True)
        await self.query(3)
        self.reader.source=Sources((P,),(A,),(GAP,),False,True)
        self.assertEqual((await self.query(4,revision=2))["member"].presence.state,GAP)

    async def test_unresolved_membership_never_recovers(self):
        await self.query()
        self.reader.source=Sources((P,),(A,),(GAP,),True,True)
        self.assertEqual((await self.query(1))["member"].presence.state,GAP)
        self.assertEqual(len(self.calls),1)

    async def test_membership_changed_during_read(self):
        async def change(*args):
            self.reader.source=Sources((P,),(B,),("home",),False,True)
            return self.rows
        self.backend._job=change
        p=(await self.query())["member"].presence
        self.assertEqual(p.state,"home")
        self.assertIsNone(p.changed_at)

    async def test_shared_tracker_is_not_two_members(self):
        self.members={"member":(P,),"other":(P,)}
        result=await self.query()
        self.assertTrue(all(r.presence.state==GAP for r in result.values()))
        self.assertFalse(self.calls)

    async def test_timeout_does_not_queue_more_recorder_reads(self):
        release=asyncio.Event()
        async def slow(*args):
            self.calls.append(args)
            await release.wait()
            return self.rows
        self.backend._job=slow
        try:
            first=await self.query()
            second=await self.query(1)
            self.assertEqual(len(self.calls),1)
            self.assertEqual(first["member"].presence.state,"not_home")
            self.assertIsNone(second["member"].presence.changed_at)
        finally:
            release.set()
            await asyncio.sleep(0)
            await asyncio.sleep(0)
        self.assertFalse(self.backend._gate.locked())

    async def test_close_invalidates_memory(self):
        await self.query()
        self.backend.close()
        with self.assertRaises(ValueError):
            await self.query(1)
        self.assertFalse(self.backend._entries)
