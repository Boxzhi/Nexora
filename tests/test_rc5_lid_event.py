"""Verify event priority, conservative discovery, optional roles and shared rendering."""
import unittest
from test_v100_provider_profiles import group,snap,all_inventory,C
from test_v100_home_foundation import Reader
from test_v100_provider_roles import inventory,candidates
from test_v100_discovery_scanner import ent,dev
from nexora_menu_test.discovery import provider_profiles as profiles,provider_roles
from nexora_menu_test.providers.home import provider,summary
from nexora_menu_test.providers.home.contract import Request

CONTACT="sensor.lid"
EVENT="event.lid"
TIME="2020-12-04T00:13:07+00:00"

class LidEvent(unittest.IsolatedAsyncioTestCase):
    async def test_priority_fallback_and_overview(self):
        b=group("home.lid",{"contact":[CONTACT],"lid_event":[EVENT]})
        p=profiles.project(snap(b),all_inventory((b,)))
        r=Reader()
        for contact,event,attrs,expected in (
            ("关着",TIME,{"event_type":"开/关","工作状态":2},"已合上"),
            ("开着",TIME,{"event_type":"开/关","工作状态":"1"},"已打开"),
            ("unavailable",TIME,{"event_type":"开/关","工作状态":2},"已合上"),
            ("关着","unknown",{"event_type":"开/关","工作状态":2},"已打开"),
            ("开着",TIME,{"event_type":"开/关","工作状态":3},"已合上"),
            ("关着",TIME,{"event_type":"一段时间门未关","工作状态":2},"已打开"),
            ("关着","2999-01-01T00:00:00+00:00",{"event_type":"开/关","工作状态":2},"已打开"),
            ("关着",TIME,{"event_type":"开/关","工作状态":True},"已打开"),
            ("unavailable","unavailable",{},"状态未知"),
        ):
            with self.subTest(contact=contact,event=event,attrs=attrs):
                r.values={CONTACT:(contact,{}),EVENT:(event,attrs)}
                out=await provider.evaluate(Request("lid","all"),p.home,r)
                self.assertEqual(out.speech,"马桶盖："+expected)
                self.assertIn("马桶盖："+expected,summary._overview_access(p.home.data,out.readings))
                self.assertEqual({x.entity_id for x in r.calls[-1][0]},{CONTACT,EVENT})

    async def test_optional_role_either_source_is_sufficient(self):
        for role,eid,state,attrs,expected in (
            ("contact",CONTACT,"开着",{},"已合上"),
            ("lid_event",EVENT,TIME,{"event_type":"开/关","工作状态":1},"已打开"),
        ):
            b=group("home.lid",{role:[eid]})
            p=profiles.project(snap(b),all_inventory((b,)))
            result=profiles.assess(p,C["home.devices.lid_all"])
            self.assertEqual(result.status,"visible")
            self.assertFalse(result.partial)
            r=Reader()
            r.values={eid:(state,attrs)}
            out=await provider.evaluate(Request("lid","all"),p.home,r)
            self.assertEqual(out.speech,"马桶盖："+expected)

    def test_discovery_requires_explicit_device_identity(self):
        entities=(ent(CONTACT,name="工作状态",device_id="d"),ent(EVENT,name="开/关",device_id="d"),
                  ent("event.other",name="开/关",device_id="other"))
        for name,count in (("马桶盖传感器",1),("门窗传感器",0)):
            view=provider_roles.discover_provider_roles(inventory(*entities,devices=(dev(id="d",name=name),)))
            rows=candidates(view,"home.lid")
            self.assertEqual(len(rows),count)
            if count:
                self.assertEqual({r.role:r.entities[0].entity_id for r in rows[0].roles},{"contact":CONTACT,"lid_event":EVENT})
