import unittest
from datetime import datetime,timezone
import test_menu
from nexora_menu_test.providers.appliances.readings import (
    numeric,number,val,sw,enum,Readings,RoleSnapshot,read_roles)
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.core.targets import TargetRef,TargetKind
from nexora_menu_test.core.quality import DataQuality
from nexora_menu_test.data_access.entity_reader import EntitySnapshot

NOW=datetime(2026,11,30,tzinfo=timezone.utc)
T=TargetRef(TargetKind.DEVICE,"test")
E=EntityRef("sensor.test","stable")

class Reader:
    def __init__(self,rows):
        self.rows=rows
        self.calls=[]
    async def async_read_selected(self,refs,attrs):
        self.calls.append((refs,attrs))
        return self.rows

class ReadingTests(unittest.IsolatedAsyncioTestCase):
    def test_numeric_legacy_format(self):
        self.assertEqual(val("0","升"),"0.0升")
        self.assertEqual(val("106.994","度"),"106.99度")
        self.assertEqual(val(-20,"℃",-50,80),"-20.0℃")
        for value in (True,False,None,"unknown","unavailable","nan","inf",float("nan"),-1,1000000001):
            self.assertEqual(val(value),"数据不可用")
        self.assertEqual(number("15",0,100),15.0)

    def test_enum_and_switch_distinguish_unknown(self):
        self.assertEqual(sw("off"),"已关闭")
        self.assertEqual(sw("unavailable"),"数据不可用")
        self.assertEqual(sw("unknown"),"状态未知")
        self.assertEqual(enum("new",{"old":"旧"}),"状态未知")

    async def test_deduplicated_role_batch_and_sources(self):
        s=EntitySnapshot(EntityRef("sensor.renamed","stable"),"0",{"a":False},last_updated=NOW)
        r=Reader((s,))
        data=await read_roles(r,"w",{"water":E,"energy":E},frozenset({"a"}))
        self.assertEqual(r.calls,[((E,),frozenset({"a"}))])
        self.assertEqual(data.state("water"),"0")
        self.assertEqual(data.attr("energy","a"),False)
        fact=data.observation(T,"energy",NOW,"a")
        self.assertEqual(fact.value,False)
        self.assertEqual(fact.source.id,"sensor.renamed")
        self.assertEqual(fact.observed_at,NOW)

    async def test_missing_and_unavailable_preserve_quality(self):
        data=await read_roles(Reader((None,)),"w",{"water":E})
        self.assertEqual(data.state("water"),"unknown")
        self.assertIsNone(data.attr("water","value"))
        self.assertEqual(data.observation(T,"water",NOW).quality,DataQuality.UNKNOWN)
        self.assertEqual(data.observation(T,"unmapped",NOW).quality,DataQuality.UNKNOWN)
        s=EntitySnapshot(E,"unavailable",{})
        data=Readings({"water":RoleSnapshot(E,s)})
        self.assertIsNone(data.observation(T,"water",NOW).value)
        self.assertEqual(data.observation(T,"water",NOW).quality,DataQuality.UNAVAILABLE)

    async def test_wrong_role_batch_and_identity_rejected(self):
        for refs,rows in [({"bogus":E},()),({"water":E},()),
                ({"water":E},(EntitySnapshot(EntityRef("sensor.test","different"),"0",{}),))]:
            with self.assertRaises(ValueError):
                await read_roles(Reader(rows),"w",refs)
