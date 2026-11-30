"""Stage 2.2 request/plan contract tests."""
import unittest
from dataclasses import FrozenInstanceError
import test_menu
from nexora_menu_test.core.targets import TargetKind, TargetRef
from nexora_menu_test.core.models import QueryRequest, QueryStep, QueryPlan, StopKind, StopCondition
from nexora_menu_test.core.periods import PeriodSpec


TARGET=TargetRef(TargetKind.DEVICE,"device-1")

def step(n, metric=None, target=TARGET):
    return QueryStep(str(n),"cap-"+str(n),"provider",QueryRequest("appliance",target,metric or "metric-"+str(n)))


class QueryModelTests(unittest.TestCase):
    def test_canonical_parameters_and_hash(self):
        a=QueryRequest("utility",TargetRef(TargetKind.ACCOUNT,"a"),"cost",
                       PeriodSpec.month(2026,11),parameters=(("year",2026),("month",11)))
        b=QueryRequest("utility",a.target,"cost",a.period,parameters=(("month",11),("year",2026)))
        self.assertEqual(a,b)
        self.assertEqual(hash(a),hash(b))

    def test_parameter_and_scope_validation(self):
        for p in [(("a",1),("a",2)),[("a",1)],(("a",True),),(("a",[]),),(("a",1.2),)]:
            with self.subTest(p=p),self.assertRaises(ValueError):
                QueryRequest("appliance",TARGET,"status",parameters=p)
        for kwargs in [{},{"metric":"status","goal":"overview"},{"metric":"status","period":"today"}]:
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                QueryRequest("appliance",TARGET,**kwargs)

    def test_unresolved_goal_cannot_execute(self):
        q=QueryRequest("appliance",TARGET,goal="overview")
        with self.assertRaises(ValueError):
            QueryStep("step","cap","provider",q)

    def test_targets_do_not_alias_each_other(self):
        a=step(1,"status")
        b=step(2,"status",TargetRef(TargetKind.DEVICE,"device-2"))
        self.assertEqual(len(QueryPlan((a,b)).primary),2)

    def test_plan_bounds(self):
        self.assertEqual(len(QueryPlan(tuple(step(n) for n in range(12)),scene_id="scene").primary),12)
        for steps,scene in [((),None),(tuple(step(n) for n in range(5)),None),
                            (tuple(step(n) for n in range(13)),"scene")]:
            with self.subTest(scene=scene,n=len(steps)),self.assertRaises(ValueError):
                QueryPlan(steps,scene_id=scene)
        for t in (0,-1,float("nan"),float("inf"),13,True):
            with self.subTest(t=t),self.assertRaises(ValueError):
                QueryPlan((step(1),),timeout=t)

    def test_duplicate_request_and_step_id(self):
        with self.assertRaises(ValueError):
            QueryPlan((step(1,"status"),step(2,"status")))
        with self.assertRaises(ValueError):
            QueryPlan((step(1,"status"),step(1,"phase")))

    def test_scoped_stop_only_supplements(self):
        a,b,c=step(1,"status"),step(2,"phase"),step(3,"remaining")
        stop=StopCondition(StopKind.DEVICE_OFF,"1",("2","3"))
        self.assertEqual(QueryPlan((a,),(b,c),(stop,)).stop_conditions,(stop,))
        for rule in (StopCondition(StopKind.DEVICE_OFF,"1",("1",)),
                     StopCondition(StopKind.DEVICE_OFF,"2",("3",)),
                     StopCondition(StopKind.DEVICE_OFF,"1",("missing",))):
            with self.subTest(rule=rule),self.assertRaises(ValueError):
                QueryPlan((a,),(b,c),(rule,))

    def test_immutable_plan(self):
        plan=QueryPlan((step(1),))
        with self.assertRaises(FrozenInstanceError):
            plan.primary=()
        with self.assertRaises(ValueError):
            QueryPlan([step(1)])
