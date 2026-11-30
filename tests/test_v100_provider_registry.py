import unittest
from dataclasses import replace
import test_menu
from nexora_menu_test.core.targets import TargetKind,TargetRef
from nexora_menu_test.core.periods import PeriodKind,PeriodSpec
from nexora_menu_test.core.models import QueryRequest,QueryStep,QueryPlan,StopCondition,StopKind
from nexora_menu_test.core.provider import CapabilitySpec,ParameterSpec,ParameterKind
from nexora_menu_test.core.registry import CapabilityRegistry

T=TargetRef(TargetKind.DEVICE,"test-device")
Q=QueryRequest("appliance",T,"status")
S=CapabilitySpec("status","test-provider","appliance",T,"status","status")

class RegistryTests(unittest.TestCase):
    def test_exact_provider_and_scope(self):
        r=CapabilityRegistry.from_providers(1,(("test-provider",(S,)),))
        self.assertEqual(r.resolve(Q),S)
        self.assertIsNone(r.resolve(replace(Q,target=TargetRef(TargetKind.DEVICE,"other"))))
        self.assertIsNone(r.resolve(replace(Q,metric="missing")))
        self.assertIsNone(r.resolve(replace(Q,period=PeriodSpec(PeriodKind.LATEST_BILL))))

    def test_duplicate_id_and_semantics(self):
        for specs in ((S,S),(S,replace(S,id="second",provider_id="other-provider"))):
            with self.assertRaises(ValueError):
                CapabilityRegistry(1,specs)

    def test_disjoint_period_capabilities(self):
        a=replace(S,id="day",periods=(PeriodKind.CALENDAR_DAY,))
        b=replace(S,id="month",periods=(PeriodKind.CALENDAR_MONTH,))
        r=CapabilityRegistry(2,(a,b))
        self.assertEqual(r.resolve(replace(Q,period=PeriodSpec.month(2026,11))),b)
        self.assertIsNone(r.resolve(Q))
        with self.assertRaises(ValueError):
            CapabilityRegistry(1,(a,replace(b,periods=(PeriodKind.CALENDAR_DAY,PeriodKind.CALENDAR_MONTH))))

    def test_required_optional_parameters(self):
        rules=(ParameterSpec("year",ParameterKind.INTEGER),ParameterSpec("channel",ParameterKind.TEXT,False))
        spec=replace(S,parameters=rules)
        r=CapabilityRegistry(1,(spec,))
        self.assertIsNone(r.resolve(Q))
        for p in ((("year","2026"),),(("year",2026),("extra",1))):
            self.assertIsNone(r.resolve(replace(Q,parameters=p)))
        self.assertEqual(r.resolve(replace(Q,parameters=(("year",2026),))),spec)

    def test_ownership_and_duplicate_provider(self):
        for regs in ((("other",(S,)),),(("test-provider",(S,)),("test-provider",()))):
            with self.assertRaises(ValueError):
                CapabilityRegistry.from_providers(1,regs)

    def test_plan_revision_and_exact_step(self):
        r=CapabilityRegistry(2,(S,))
        step=QueryStep("one",S.id,S.provider_id,Q)
        r.validate_plan(QueryPlan((step,),registry_revision=2))
        for plan in (QueryPlan((step,),registry_revision=1),
                     QueryPlan((replace(step,provider_id="other"),),registry_revision=2),
                     QueryPlan((replace(step,capability_id="other"),),registry_revision=2)):
            with self.assertRaises(ValueError):
                r.validate_plan(plan)

    def test_cross_target_stop_not_allowed(self):
        second=replace(S,id="phase",target=TargetRef(TargetKind.DEVICE,"other"),metric="phase")
        other=replace(Q,target=second.target,metric="phase")
        r=CapabilityRegistry(2,(S,second))
        a,b=QueryStep("a",S.id,S.provider_id,Q),QueryStep("b",second.id,second.provider_id,other)
        p=QueryPlan((a,),(b,),(StopCondition(StopKind.DEVICE_OFF,"a",("b",)),),registry_revision=2)
        with self.assertRaises(ValueError):
            r.validate_plan(p)

    def test_immutable_snapshot_indexes(self):
        r=CapabilityRegistry(1,(S,))
        with self.assertRaises(TypeError):
            r._by_id["bad"]=S
