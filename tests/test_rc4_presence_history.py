"""Synthetic history cases; no real household identifiers or records."""
import unittest
import test_menu
from nexora_menu_test.providers.home.presence_history import (
    GAP,Presence,aggregate,merged_states,replay,resolve,
)

class PresenceHistoryTests(unittest.TestCase):
    def test_aggregate(self):
        self.assertEqual(aggregate(("home",GAP)),"home")
        self.assertEqual(aggregate(("not_home","not_home")),"not_home")
        self.assertEqual(aggregate(("not_home",GAP)),GAP)
        self.assertEqual(aggregate(()),GAP)

    def test_recovery_same_state_not_new_transition(self):
        rows={"a":[(0,"home"),(10,"not_home"),(20,GAP),(30,"not_home"),(40,GAP)]}
        result=replay(("a",),rows,0,50)
        self.assertEqual(result,Presence("not_home",10,40))
        self.assertEqual(resolve(GAP,result,0),Presence("not_home",10,40,True))

    def test_first_connected_tracker_and_second_disconnect(self):
        rows={"a":[(0,"not_home"),(10,"home"),(30,"not_home")],
              "b":[(0,"not_home"),(20,"home"),(40,"not_home")]}
        self.assertEqual(replay(("a","b"),rows,0,35).changed_at,10)
        self.assertEqual(replay(("a","b"),rows,0,50).changed_at,40)

    def test_missing_history_not_all_disconnected(self):
        result=replay(("a","b"),{"a":[(0,"not_home")]},0,100)
        self.assertEqual(result.state,GAP)
        self.assertIsNone(result.changed_at)

    def test_initial_anchor_not_transition(self):
        result=replay(("a",),{"a":[(-10,"home")]},0,100)
        self.assertEqual(result,Presence("home",None,100))
        self.assertEqual(replay(("a",),{"a":[(0,GAP),(10,"home")]},0,100).changed_at,None)

    def test_handover_pulse_and_simultaneous_batch(self):
        rows={"a":[(0,"home"),(10,"not_home")],
              "b":[(0,"not_home"),(11,"home")]}
        self.assertEqual(replay(("a","b"),rows,0,30).changed_at,None)
        rows["b"][-1]=(10,"home")
        self.assertEqual(merged_states(("a","b"),rows,0,30),((0,"home"),))

    def test_gap_opposite_state_and_provisional_edge(self):
        rows={"a":[(0,"home"),(10,GAP),(20,"not_home")]}
        self.assertEqual(replay(("a",),rows,0,21).state,"home")
        self.assertEqual(replay(("a",),rows,0,23).changed_at,20)

    def test_single_router_direct_short_transitions_preserved(self):
        rows={"a":[(0,"home"),(10,"not_home"),(11,"home")]}
        self.assertEqual(replay(("a",),rows,0,30).changed_at,11)

    def test_live_priority_and_expired_recovery(self):
        old=Presence("home",10,20)
        self.assertEqual(resolve("not_home",old,0),Presence("not_home"))
        self.assertEqual(resolve(GAP,old,21),Presence(GAP))
        self.assertEqual(resolve("home",old,0),old)

    def test_current_source_set_only(self):
        history={"a":[(0,"not_home"),(10,"home")],"b":[(0,"not_home")]}
        self.assertEqual(replay(("a","b"),history,0,30).state,"home")
        self.assertEqual(replay(("b",),history,0,30).state,"not_home")
        self.assertEqual(replay(("b","new"),history,0,30).state,GAP)
