import unittest
from datetime import datetime,timezone
from dataclasses import replace
from types import SimpleNamespace as NS
import test_menu
from nexora_menu_test.providers.appliances.provider import (
    ApplianceProvider,TARGETS,build_bindings,source_key,period_for,render)
from nexora_menu_test.providers.appliances.contract import METRICS,ROLES
from nexora_menu_test.core.targets import TargetKind,TargetRef
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.core.models import QueryRequest
from nexora_menu_test.core.registry import CapabilityRegistry
from nexora_menu_test.core.execution import ExecutionContext
from nexora_menu_test.core.periods import PeriodKind
from nexora_menu_test.core.quality import QueryStatus
from nexora_menu_test.data_access.entity_reader import EntitySnapshot

NOW=datetime(2026,11,30,tzinfo=timezone.utc)
def data():
    return {d:{"name":"测试"+d,"ids":{k:"sensor.test_"+d+"_"+k for k in roles}}
            for d,roles in ROLES.items()}

class Reader:
    def __init__(self):
        self.calls=[]
        self.states={}
    def reference(self,eid):
        return EntityRef(eid,"reg:"+eid)
    async def async_read_selected(self,refs,attrs):
        self.calls.append((refs,attrs))
        return tuple(EntitySnapshot(r,self.states.get(r.entity_id,"unknown"),{}) for r in refs)

class ApplianceProviderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.reader=Reader()
        self.bindings=build_bindings(source_key(data()),self.reader)
        self.provider=ApplianceProvider()
        self.ctx=ExecutionContext(self.bindings,self.reader,None,NOW,12,0,lambda:True,lambda:0)

    async def test_all_78_specs_and_queries(self):
        specs=await self.provider.async_capabilities(self.bindings)
        self.assertEqual(len(specs),78)
        registry=CapabilityRegistry(0,specs)
        for d,metrics in METRICS.items():
            for q in metrics:
                with self.subTest(device=d,metric=q):
                    request=QueryRequest("appliance",TARGETS[d],q,period_for(d,q))
                    self.assertIsNotNone(registry.resolve(request))
                    reply=await self.provider.async_evaluate(request,self.ctx)
                    self.assertEqual(reply.result.status,QueryStatus.COMPLETED)
                    self.assertTrue(reply.result.observations)
                    self.assertIsNone(reply.result.legacy_text)
                    self.assertTrue(render(reply))
        print("V100_NATIVE_APPLIANCE_CAPABILITIES=78")

    async def test_lifetime_period_and_power_off(self):
        self.reader.states.update({"sensor.test_w_power":"off","sensor.test_w_totalenergy":"10.25"})
        req=QueryRequest("appliance",TARGETS["w"],"totalenergy",period_for("w","totalenergy"))
        reply=await self.provider.async_evaluate(req,self.ctx)
        fact=next(o for o in reply.result.observations if o.metric=="result.totalenergy")
        self.assertEqual(fact.value,10.25)
        self.assertEqual(fact.period.kind,PeriodKind.LIFETIME)
        self.assertIn("10.25度",render(reply))
        wrong=replace(req,period=None)
        self.assertEqual((await self.provider.async_query(wrong,self.ctx)).status,QueryStatus.UNSUPPORTED)

    async def test_no_cross_target_or_unbound_query(self):
        for req in (QueryRequest("appliance",TARGETS["f"],"totalwater"),
                    QueryRequest("lights",TARGETS["f"],"status"),
                    QueryRequest("appliance",TargetRef(TargetKind.DEVICE,"other"),"status")):
            self.assertEqual((await self.provider.async_query(req,self.ctx)).status,QueryStatus.UNSUPPORTED)
        self.assertEqual(self.reader.calls,[])
        ctx=replace(self.ctx,bindings=build_bindings(source_key({"w":data()["w"]}),self.reader))
        self.assertEqual((await self.provider.async_query(QueryRequest("appliance",TARGETS["ac"],"count"),ctx)).status,
                         QueryStatus.NOT_CONFIGURED)

    def test_mapping_validation_and_missing_roles(self):
        for d in ({},{"unknown":{}},{"w":{"name":"w","ids":{"bogus":"sensor.test"}}},
                  {"w":{"name":"w","ids":{"power":"not-an-id"}}}):
            with self.assertRaises(ValueError):
                source_key(d)
        partial=build_bindings(source_key({"w":{"name":"w","ids":{"power":"switch.test","cycle":None}}}),self.reader)
        self.assertEqual(len(partial.bindings[0].roles),1)
