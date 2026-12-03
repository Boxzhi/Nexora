import unittest
from dataclasses import replace
from datetime import datetime,timezone
from unittest.mock import AsyncMock,patch
from types import SimpleNamespace
from collections import Counter
import test_v053_menu_regression as regression
from nexora_menu_test.query_planner import QueryPlanner,Step
from nexora_menu_test.menu import PARAMETERS,parse_parameter
from nexora_menu_test.executor import ExecutionResult
from nexora_menu_test.core.bindings import BindingSnapshot
from nexora_menu_test.core.execution import ExecutionContext
from nexora_menu_test.core.quality import QueryStatus,quality_tags
from nexora_menu_test.core.periods import PeriodKind
from nexora_menu_test.providers.legacy import LegacyProvider,make_dispatch

TODAY=regression.TODAY
NOW=datetime.combine(TODAY,datetime.min.time(),timezone.utc)

def context(current=lambda:True,deadline=12):
    return ExecutionContext(BindingSnapshot(0),None,None,NOW,deadline,0,current,lambda:0)

def reply(text="legacy speech",kind="action_done"):
    return ExecutionResult(response=SimpleNamespace(as_dict=lambda:{
        "response_type":kind,"speech":{"plain":{"speech":text}}}))

class LegacyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.menu=regression.mod.Menu(regression.CATS,settings=regression.SET)
        self.menu.install_scene_layout(regression.build_layout(self.menu))
        self.planner=QueryPlanner(self.menu)
        self.dispatch=AsyncMock(return_value=reply())
        self.provider=LegacyProvider(self.menu,self.dispatch)

    def step(self,cid):
        cap=self.menu.capabilities[cid]
        kind=cap.get("parameter")
        params=parse_parameter(kind,regression.INPUTS[kind],TODAY,
            base_year=TODAY.year+cap.get("parameter_year_offset",0)) if kind else {}
        return Step(self.planner.registry.by_id[cid].key,cid,tuple(sorted(params.items())))

    async def test_every_registered_capability_preserves_exact_dispatch(self):
        for cid in self.menu.capabilities:
            with self.subTest(cid=cid):
                step=self.step(cid)
                prepared=self.provider.prepare(step,TODAY)
                result=await self.provider.async_query_step(step,context())
                self.assertEqual(result.request,prepared.request)
                self.assertEqual(result.status,QueryStatus.COMPLETED)
                self.assertEqual(result.legacy_text,"legacy speech")
                self.assertEqual(quality_tags(result),{"unstructured"})
                self.assertEqual(result.observations,())
                args=self.dispatch.call_args.args
                self.assertEqual(args[0]["id"],cid)
                self.assertEqual(args[1],self.menu._query(cid,dict(step.params)))
        self.assertEqual(self.dispatch.await_count,443)
        print("V100_LEGACY_CAPABILITIES=443")

    def test_every_scene_preserves_original_member_steps(self):
        count=0
        for sid,spec in self.menu.scenes.items():
            cap=self.menu.capabilities[spec.members[0]]
            params=dict(self.step(cap["id"]).params)
            plan=self.planner.menu_plan(sid,params,lambda c:True,None,TODAY)
            invocations=[self.provider.prepare(s,TODAY) for s in plan.primary+plan.supplements]
            self.assertEqual(Counter(i.step.capability for i in invocations),Counter(spec.members))
            count+=len(invocations)
        self.assertEqual(len(self.menu.scenes),150)
        # RC.1 4D.1 adds one existing registered capability to the
        # overview scene. Preserve exact member/slot checks above and
        # explicitly assert the intended two-member overview.
        self.assertEqual(self.menu.scenes["scene.home.overview"].members,
                         ("home.overview.overview_all","home.overview.apps_on_all"))
        self.assertEqual(count,375)
        print("V100_LEGACY_SCENES=150; members=375")

    def test_absolute_dates_and_account_scope(self):
        a=self.step("utility.electric.j.history.day.h_day_explicit")
        self.assertEqual(self.provider.prepare(a,TODAY).request.period.kind,PeriodKind.CALENDAR_DAY)
        j=self.provider.prepare(self.step("utility.electric.j.basic.balance"),TODAY).request
        l=self.provider.prepare(self.step("utility.electric.l.basic.balance"),TODAY).request
        self.assertNotEqual(j.target,l.target)

    async def test_wrong_key_and_params_rejected_before_dispatch(self):
        step=self.step("utility.electric.j.history.day.h_day_explicit")
        for wrong in (replace(step,key=replace(step.key,account="l")),
                      replace(step,params=(("year",2099),("month",1),("day",1))),
                      replace(step,params=(("year",2024),("month",1),("day",1),("day",2)))):
            with self.assertRaises(ValueError):
                await self.provider.async_query_step(wrong,context())
        self.dispatch.assert_not_awaited()

    async def test_unavailable_expired_cancelled_and_invalid_result(self):
        step=self.step("utility.electric.j.basic.balance")
        hidden=LegacyProvider(self.menu,self.dispatch,visible=lambda cap:False)
        self.assertEqual((await hidden.async_query_step(step,context())).status,QueryStatus.UNSUPPORTED)
        self.assertEqual((await self.provider.async_query_step(step,context(deadline=0))).status,QueryStatus.TIMEOUT)
        self.assertEqual((await self.provider.async_query_step(step,context(lambda:False))).status,QueryStatus.CANCELLED)
        self.dispatch.assert_not_awaited()
        self.dispatch.return_value=reply("",kind="error")
        self.assertEqual((await self.provider.async_query_step(step,context())).status,QueryStatus.ERROR)
        self.dispatch.return_value=ExecutionResult(error="legacy failure")
        self.assertEqual((await self.provider.async_query_step(step,context())).status,QueryStatus.ERROR)

    async def test_dispatch_adapter_reuses_old_executor(self):
        with patch("nexora_menu_test.providers.legacy.execute_readonly",new_callable=AsyncMock) as old:
            d=make_dispatch(hass=None,conversation_api=None,intent_api=None,handler_for=None,
                           resolver=None,u=None,get_state=None,logger=None)
            c=context()
            await d({"id":"test"},"reply",c)
            self.assertIs(old.call_args.kwargs["current"],c.is_current)
            self.assertEqual(old.call_args.kwargs["reply"],"reply")


    async def test_all_443_steps_through_original_strict_executor(self):
        """Real legacy executor, HA boundary doubles; no provider I/O."""
        import logging
        expected={}
        native=SimpleNamespace(_trigger_intents_config={})
        async def recognize(probe,strict_intents_only):
            self.assertTrue(strict_intents_only)
            self.assertEqual(probe.text,expected["reply"].sentence)
            return SimpleNamespace(unmatched_entities=(),
                intent=SimpleNamespace(name=expected["cap"]["intent"]),
                entities_list=[SimpleNamespace(name=k,value=v) for k,v in expected["slots"].items()])
        native.async_recognize_intent=recognize
        api=SimpleNamespace(async_get_agent=lambda hass,agent:native,
                            ConversationInput=SimpleNamespace)
        async def handle(hass,platform,name,slots,sentence,ctx,language,**kwargs):
            self.assertEqual(name,expected["cap"]["intent"])
            self.assertEqual(sentence,expected["reply"].sentence)
            self.assertEqual({k:v["value"] for k,v in slots.items()},expected["slots"])
            return reply("verified raw reply").response
        handle_mock=AsyncMock(side_effect=handle)
        intents=SimpleNamespace(async_handle=handle_mock)
        handlers={name:object() for name in {c["intent"] for c in self.menu.capabilities.values()}}
        resolver=SimpleNamespace(targets={},status=lambda cap,get_state:"visible",
                                 invalidate=lambda:None)
        u=SimpleNamespace(context=SimpleNamespace(user_id="synthetic"),device_id=None,
                          satellite_id=None,language="zh-Hans")
        dispatch=make_dispatch(hass=None,conversation_api=api,intent_api=intents,
            handler_for=handlers.get,resolver=resolver,u=u,get_state=lambda e:None,
            logger=logging.getLogger("test"))
        provider=LegacyProvider(self.menu,dispatch)
        for i,cid in enumerate(self.menu.capabilities):
            with self.subTest(cid=cid):
                step=self.step(cid)
                inv=provider.prepare(step,TODAY)
                cap=self.menu.capabilities[cid]
                slots=dict(inv.reply.slots)
                if cap.get("native_slots"):
                    entity=resolver.targets.setdefault(cap["category"],f"light.test_{i}")
                    slots["luxe_light_id"]=entity
                expected.update(cap=cap,reply=inv.reply,slots=slots)
                result=await provider.async_query_step(step,context())
                self.assertEqual(result.status,QueryStatus.COMPLETED)
                self.assertEqual(result.legacy_text,"verified raw reply")
        self.assertEqual(handle_mock.await_count,443)
        print("V100_STRICT_EXECUTOR_DISPATCH=443")
        # A malformed native recognition result must never reach intent handling.
        step=self.step("utility.electric.j.basic.balance")
        inv=provider.prepare(step,TODAY)
        expected.update(cap=self.menu.capabilities[step.capability],reply=inv.reply,
                        slots={**inv.reply.slots,"utility_metric":"debt"})
        result=await provider.async_query_step(step,context())
        self.assertEqual(result.status,QueryStatus.ERROR)
        self.assertEqual(handle_mock.await_count,443)

    def test_latest_meter_read_does_not_invent_bill_period(self):
        request=self.provider.prepare(self.step("utility.water.read"),TODAY).request
        self.assertIsNone(request.period)
