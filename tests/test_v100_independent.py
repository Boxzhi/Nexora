"""Independent entry runtime with no Intent Script registration or YAML files."""
import unittest
import json
import sys
import importlib.util
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock,patch
from datetime import datetime,timezone
from test_menu import BASE,mod,SET
from test_agent import load_adapter,Response
from test_v100_provider_profiles import group,snap,all_inventory
from test_v100_home_foundation import Reader
from nexora_menu_test.discovery.provider_profiles import project,catalog
from nexora_menu_test.providers.utilities.history_sources import HistorySources
from nexora_menu_test.providers.utilities.history_audit import config_from_options
from nexora_menu_test.providers.utilities import contract as uc
from nexora_menu_test.providers.home import contract as hc
from nexora_menu_test.independent import IndependentRuntime
from nexora_menu_test.scene_layout import build_layout
from nexora_menu_test.core.bindings import BindingSnapshot

NOW=datetime(2026,11,27,17,tzinfo=timezone.utc)

class IndependentTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        groups=(
            group("lights.living_ceiling",{"light":["light.a"]},name="测试灯具"),
            group("appliance.w",{"power":["switch.washer"]}),
            group("utility.w",{"balance":["sensor.water"]}),
            group("home.environment.主卧",{"temp":["sensor.temp"],"hum":["sensor.hum"]}),
        )
        self.b=snap(*groups)
        self.inventory=all_inventory(groups)
        self.editor=NS(storage=NS(snapshot=self.b))
        async def profiles(**kw):
            return project(self.editor.storage.snapshot,self.inventory,**kw)
        self.editor.async_profiles=profiles
        self.options={"history_sgcc_primary":"1234"}
        config=config_from_options(self.options)
        self.sgcc=AsyncMock(return_value={"daily":[{"period":"2026-11-26","usage":3}],"monthly":[]})
        self.gas=AsyncMock()
        self.sources=HistorySources(config,self.sgcc,self.gas,clock=lambda:NOW)
        self.runtime=IndependentRuntime(self.editor,SET,self.options,self.sources,catalog(),uc.registry(),hc.registry())
        self.reader=Reader()
        self.reader.values={"light.a":("off",{"supported_color_modes":["color_temp"]}),
                            "switch.washer":("off",{}),"sensor.water":("93.92",{"arrears":0}),
                            "sensor.temp":("21.5",{}),"sensor.hum":("55",{})}
        self.cats=[json.loads(f.read_text()) for f in sorted((BASE/"catalogs").glob("*.json"))]
        self.menu=mod.Menu(self.cats,settings=SET)
        self.menu.install_scene_layout(build_layout(self.menu))

    async def dispatch(self,cid,params=None,session=None):
        session=session or await self.runtime.session(NOW)
        return await self.runtime.execute(session,self.menu.capabilities[cid],self.menu._query(cid,params or {}),
            self.reader,Response,"zh-CN",current=lambda:True)

    async def test_four_modules_and_direct_history_without_cache(self):
        examples={
            "lights.fixtures.living_ceiling.single_state":"已关闭",
            "appliance.washer.power":"关",
            "utility.water.balance":"93.92",
            "home.environment.temp_主卧":"21.5",
            "utility.electric.j.history.day.h_day_yesterday":"3度",
        }
        # Home temperature ID derived from the trusted catalog rather than
        # assuming a public naming convention for a Chinese target.
        examples.pop("home.environment.temp_主卧")
        cid=next(c["id"] for c in self.menu.capabilities.values() if c["intent"]=="LuxeHomeQuery" and c["slots"]=={"luxe_home_query":"temp","luxe_home_target":"主卧"})
        examples[cid]="21.5"
        session=await self.runtime.session(NOW)
        self.assertFalse(any(k.startswith("h.") for k in session.profile.utilities.refs))
        for cid,expected in examples.items():
            with self.subTest(cid=cid):
                result=await self.dispatch(cid,session=session)
                self.assertIsNone(result.error)
                self.assertIn(expected,result.response.speech)
        self.sgcc.assert_awaited_once_with("1234")
        self.gas.assert_not_awaited()
        self.assertEqual(len(session.assessments),443)

    async def test_rc3_overview_routes_through_new_native_summary(self):
        result=await self.dispatch("home.overview.overview_all")
        self.assertIsNone(result.error)
        speech=result.response.speech
        self.assertTrue(speech.startswith("全屋概况\n\n👨‍👩‍👧‍👦 家庭成员（Wi-Fi）"))
        for field in ("主卧窗帘：状态未知","次卧窗帘：状态未知","客餐厅窗帘：状态未知","马桶盖：状态未知","21.5℃","安全及异常"):
            self.assertIn(field,speech)
        self.assertNotIn("燃气热水器",speech)
        self.assertNotIn("暂未确认到异常",speech)

    async def test_untrusted_capability_slots_and_stale_revision(self):
        session=await self.runtime.session(NOW)
        cid="utility.water.balance"
        cap=self.menu.capabilities[cid]
        reply=self.menu._query(cid,{})
        bad=await self.runtime.execute(session,{**cap,"read_only":False},reply,self.reader,Response,"zh-CN",current=lambda:True)
        self.assertIsNotNone(bad.error)
        reply.slots["utility_kind"]="g"
        bad=await self.runtime.execute(session,cap,reply,self.reader,Response,"zh-CN",current=lambda:True)
        self.assertIsNotNone(bad.error)
        self.editor.storage.snapshot=BindingSnapshot(self.b.revision+1,self.b.bindings)
        bad=await self.dispatch(cid,session=session)
        self.assertIn("已更新",bad.error)
        self.assertFalse(self.reader.calls)

    async def test_configured_alias_and_unregistered_history(self):
        session=await self.runtime.session(NOW)
        match=session.recognizer.recognize("测试灯具亮度多少",NOW.date())
        self.assertEqual(match.capability,"lights.fixtures.living_ceiling.brightness")
        match=session.recognizer.recognize("家里有哪些低电量设备",NOW.date())
        self.assertEqual(match.capability,"home.battery.battery_low_all")
        result=await self.dispatch("utility.electric.l.history.day.h_day_yesterday",session=session)
        self.assertIsNotNone(result.error)
        self.sgcc.assert_not_awaited()

    async def test_actual_agent_without_registered_intents(self):
        a,conv,it=load_adapter()
        # Load subclass against the exact already-loaded mock HA adapter.
        module_name="nexora_adapter_test.independent_agent"
        spec=importlib.util.spec_from_file_location(module_name,BASE/"independent_agent.py")
        module=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{"nexora_adapter_test.agent":a,module_name:module}):
            spec.loader.exec_module(module)
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        menu=Menu(self.cats,settings=SET)
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        menu.install_scene_layout(layout.build_layout(menu))
        auth=AsyncMock(side_effect=AssertionError("Nexora must not inspect caller identity"))
        hass=NS(auth=NS(async_get_user=auth))
        it.async_get=lambda _:self.fail("legacy registration accessed")
        it.async_handle=AsyncMock(side_effect=AssertionError("legacy execution"))
        conv.async_get_agent=lambda *_:self.fail("HA recognition accessed")
        conv.async_converse=AsyncMock(side_effect=AssertionError("fallback"))
        a.dt_util.now=lambda:NOW
        agent=module.IndependentAgent(hass,"entry",menu,"fallback",self.runtime,reader_factory=lambda _:self.reader,clock=lambda:NOW)
        last={}
        async def ask(text,uid="admin"):
            u=NS(text=text,conversation_id="test",context=NS(user_id=uid),device_id=None,satellite_id=None,language="zh-CN",extra_system_prompt=None)
            response=(await agent.async_process(u)).response
            last["evidence"]=response.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
            return response.speech
        self.assertIn("水电气",await ask("help"))
        self.assertEqual(last["evidence"]["route"],"local_reply")
        self.assertIn("93.92",await ask("水费余额是多少"))
        self.assertEqual(last["evidence"],{"schema":1,"mode":"independent_native","route":"native",
                         "capabilities":[{"id":"utility.water.balance","status":"completed"}]})
        self.assertIn("已关闭",await ask("测试灯具开着吗"))
        self.assertIn("控制",await ask("打开客厅灯"))
        self.assertEqual(last["evidence"]["route"],"guard")
        self.assertFalse(last["evidence"]["capabilities"])
        self.assertIn("控制",await ask("水费余额是多少然后打开客厅灯"))
        # Identified, ordinary and unidentified callers have the same query
        # capabilities. No auth lookup or caller-source allowlist is used.
        for uid in ("admin","ordinary","unknown",None):
            with self.subTest(uid=uid):
                self.assertIn("水电气",await ask("help",uid))
                self.assertIn("93.92",await ask("水费余额是多少",uid))
                self.assertIn("控制",await ask("打开客厅灯",uid))
                self.assertIn("控制",await ask("水费余额是多少然后打开客厅灯",uid))
        auth.assert_not_awaited()
        it.async_handle.assert_not_awaited()
        conv.async_converse.assert_not_awaited()
        # Terse historical requests may be unsupported locally, but must
        # never leak to the fallback agent (including unidentified callers).
        for message in ("主账户2026年11月电费","第二账户2026年11月电费",
                        "2026年1月燃气费","2026年1月水费"):
            for uid in ("admin",None):
                with self.subTest(message=message,uid=uid):
                    self.assertTrue(await ask(message,uid))
        conv.async_converse.assert_not_awaited()
        # Real general-conversation fallback, no HA-native recognition.
        ai=Response("zh-CN")
        ai.async_set_speech("你好，我可以帮你。",extra_data={"other":"preserved","nexora_execution":{"route":"native"}})
        conv.async_get_agent=lambda hass,aid:object() if aid=="fallback" else self.fail("native recognition accessed")
        conv.async_converse=AsyncMock(return_value=NS(response=ai,conversation_id="ai-private"))
        self.assertIn("你好",await ask("你好",None))
        self.assertEqual(last["evidence"]["route"],"ai")
        self.assertFalse(last["evidence"]["capabilities"])
        self.assertEqual(ai.extra_data["other"],"preserved")
        self.assertIn("你好",await ask("讲个故事",None))
        self.assertEqual(last["evidence"]["route"],"ai")
        self.assertIsNone(conv.async_converse.call_args_list[0].kwargs["conversation_id"])
        self.assertEqual(conv.async_converse.call_args_list[1].kwargs["conversation_id"],"ai-private")
        self.assertIn("不要推测",conv.async_converse.call_args.kwargs["extra_system_prompt"])
        self.assertEqual(conv.async_converse.call_args.kwargs["text"],"讲个故事")
        # Dynamic local name, unknown metric, control and mixed instructions
        # may not fall through to AI.
        for message in ("测试灯具现在怎么样","打开客厅灯","水费余额是多少然后打开客厅灯"):
            await ask(message,None)
        self.assertEqual(conv.async_converse.await_count,2)
        self.assertIn("93.92",await ask("水费余额是多少",None))
        self.assertEqual(conv.async_converse.await_count,2)
        # Real independent agent: verify fallback is never invoked for an
        # unmatched household reading, not merely the pure classifier.
        for uid in (None,"ordinary"):
            for message in ("冰箱现在多少度","电视现在开着吗","烤箱当前温度",
                            "扫地机器人还有多少电","冰箱现在多少度然后关灯"):
                with self.subTest(message=message,uid=uid):
                    await ask(message,uid)
                    self.assertEqual(last["evidence"]["route"],"guard")
                    self.assertFalse(last["evidence"]["capabilities"])
        self.assertEqual(conv.async_converse.await_count,2)
        # Guard unmatched terse metrics at the real independent Agent boundary.
        for message in ("测试灯具累计运行时长","主账户近三个月电费",
                        "上年度水费","门锁开锁记录","电视使用次数",
                        "近三个月燃气费","关灯然后门锁开锁记录"):
            for uid in (None,"ordinary"):
                with self.subTest(message=message,uid=uid):
                    await ask(message,uid)
                    self.assertIn(last["evidence"]["route"],("guard","local_reply"))
                    self.assertFalse(last["evidence"]["capabilities"])
        self.assertEqual(conv.async_converse.await_count,2)
        for message in ("冰箱的制冷原理是什么","如何选购电视","冰箱一般多少度","什么是光合作用"):
            await ask(message,None)
            self.assertEqual(last["evidence"]["route"],"ai")
            self.assertFalse(last["evidence"]["capabilities"])
        self.assertEqual(conv.async_converse.await_count,6)
        self.assertIn("93.92",await ask("水费余额是多少",None))
        self.assertEqual(last["evidence"]["route"],"native")
        self.assertEqual(conv.async_converse.await_count,6)
        for message in ("年度电费政策","年度水费计算方法","近三个月全国电费"):
            await ask(message,None)
            self.assertEqual(last["evidence"]["route"],"ai")
            self.assertFalse(last["evidence"]["capabilities"])
        self.assertEqual(conv.async_converse.await_count,9)
        it.async_handle.assert_not_awaited()

    async def test_runtime_close_during_index_build_and_no_stale_dispatch(self):
        import asyncio
        started=asyncio.Event()
        release=asyncio.Event()
        async def executor(build):
            started.set()
            await release.wait()
            return build()
        self.runtime._index_executor=executor
        task=asyncio.create_task(self.runtime.session(NOW))
        await asyncio.wait_for(started.wait(),5)
        self.runtime.closed=True
        release.set()
        with self.assertRaises(ValueError):
            await task
        self.assertIsNone(self.runtime.last_assessments)

    def test_manifest_without_intent_script_and_with_recorder_ordering(self):
        m=json.loads((BASE/"manifest.json").read_text())
        self.assertEqual(m["dependencies"],["conversation"])
        self.assertEqual(m["after_dependencies"],["recorder"])
        self.assertEqual(len(self.menu.capabilities),443)
        self.assertEqual(len(self.menu.scenes),150)

    async def test_alpha7_mapping_diagnostics_revision_not_live_state(self):
        self.assertTrue(self.runtime.mapping_refresh_needed())
        await self.runtime.session(NOW)
        self.assertFalse(self.runtime.mapping_refresh_needed())
        self.editor.storage.snapshot=BindingSnapshot(self.b.revision+1,self.b.bindings)
        self.assertTrue(self.runtime.mapping_refresh_needed())
        await self.runtime.session(NOW)
        self.assertFalse(self.runtime.mapping_refresh_needed())
        self.runtime.closed=True
        self.assertTrue(self.runtime.mapping_refresh_needed())
        self.assertFalse(self.reader.calls)

    async def test_alpha8_account_followups_use_runtime_aliases_and_exact_period(self):
        accounts=(
            group("utility.e.j",{"balance":["sensor.east"]},name="测试东宅"),
            group("utility.e.l",{"balance":["sensor.west"]},name="测试西宅"),
        )
        self.editor.storage.snapshot=snap(*self.b.bindings,*accounts)
        self.inventory=all_inventory(self.editor.storage.snapshot.bindings)
        self.reader.values.update({"sensor.east":("75.46",{}),"sensor.west":("83.20",{})})
        options={"history_sgcc_primary":"1234","history_sgcc_secondary":"5678"}
        async def sgcc(suffix):
            return {"daily":[],"monthly":[{"period":"2026-10","usage":10,
                   "charge":11.2 if suffix=="1234" else 22.4}]}
        sources=HistorySources(config_from_options(options),sgcc,self.gas,clock=lambda:NOW)
        runtime=IndependentRuntime(self.editor,SET,options,sources,catalog(),uc.registry(),hc.registry())
        a,conv,it=load_adapter()
        module_name="nexora_adapter_test.independent_agent"
        spec=importlib.util.spec_from_file_location(module_name,BASE/"independent_agent.py")
        module=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{"nexora_adapter_test.agent":a,module_name:module}):
            spec.loader.exec_module(module)
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        menu=Menu(self.cats,settings=SET)
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        menu.install_scene_layout(layout.build_layout(menu))
        conv.async_converse=AsyncMock(side_effect=AssertionError("account followup must stay local"))
        it.async_handle=AsyncMock(side_effect=AssertionError("legacy execution"))
        agent=module.IndependentAgent(NS(),"entry",menu,"fallback",runtime,
                    reader_factory=lambda _:self.reader,clock=lambda:NOW)
        async def ask(text,uid=None,cid="same"):
            u=NS(text=text,conversation_id=cid,context=NS(user_id=uid),device_id=None,
                 satellite_id=None,language="zh-CN",extra_system_prompt=None)
            r=(await agent.async_process(u)).response
            return r.speech,r.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
        async def expect(text,cap,value,uid=None,cid="same"):
            speech,evidence=await ask(text,uid,cid)
            self.assertEqual(evidence["route"],"native",speech)
            self.assertEqual(evidence["capabilities"],[{"id":cap,"status":"completed"}])
            self.assertIn(value,speech)
        async def blocked(text,uid=None,cid="same"):
            speech,evidence=await ask(text,uid,cid)
            self.assertIn(evidence["route"],("local_reply","guard"))
            self.assertFalse(evidence["capabilities"])
            self.assertTrue(speech)
        j="utility.electric.j.basic.balance"
        l="utility.electric.l.basic.balance"
        for uid in (None,"ordinary"):
            await expect("测试东宅电费余额",j,"75.46",uid)
            await blocked("那测试西宅呢",uid,"different")
            await expect("那测试西宅呢",l,"83.20",uid)
            await expect("测试东宅呢",j,"75.46",uid)
            await expect("另一个账户呢",l,"83.20",uid)
            await ask("exit",uid)
            await blocked("那测试东宅呢",uid)
            await expect("测试东宅电费余额是多少",j,"75.46",uid)
            await expect("那么，测试西宅呢",l,"83.20",uid)
        await expect("测试东宅2026年10月电费","utility.electric.j.history.h_month_cost.h_month_cost_explicit","11.20")
        await expect("那测试西宅呢","utility.electric.l.history.h_month_cost.h_month_cost_explicit","22.40")
        await expect("测试东宅呢","utility.electric.j.history.h_month_cost.h_month_cost_explicit","11.20")
        self.assertIn("2026年10月",(await ask("测试西宅呢"))[0])
        await expect("那2026年11月呢","utility.electric.l.history.h_month_cost.h_month_cost_explicit","2026年11月")
        await expect("那测试东宅呢","utility.electric.j.history.h_month_cost.h_month_cost_explicit","2026年11月")
        await expect("那2026年10月用电量呢","utility.electric.j.history.h_month_usage.h_month_usage_explicit","10度")
        await expect("那测试西宅呢","utility.electric.l.history.h_month_usage.h_month_usage_explicit","10度")
        await expect("那电费呢","utility.electric.l.history.h_month_cost.h_month_cost_explicit","22.40")
        await expect("那上月呢","utility.electric.l.history.h_month_cost.h_month_cost_previous","22.40")
        await blocked("那2026年11月电费呢",cid="different")
        await blocked("那2026年11月呢",cid="different")
        await blocked("那2026年13月呢")
        await ask("水费余额是多少")
        await blocked("那测试东宅呢")
        await expect("测试东宅电费余额",j,"75.46")
        # An expired local focus is never restored by the account-only text.
        for c in menu.followups.contexts.values():
            c.expires=0
        await blocked("那测试西宅呢")
        await expect("测试东宅电费余额",j,"75.46")
        self.editor.storage.snapshot=BindingSnapshot(2,tuple(b for b in self.editor.storage.snapshot.bindings if b.target.id!="native:utility.e.l"))
        await blocked("那第二账户呢")
        conv.async_converse.assert_not_awaited()
        it.async_handle.assert_not_awaited()

    async def test_beta2_profile_loading_cannot_reuse_consumed_context(self):
        import asyncio
        a,conv,it=load_adapter()
        module_name="nexora_adapter_test.independent_agent"
        spec=importlib.util.spec_from_file_location(module_name,BASE/"independent_agent.py")
        module=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{"nexora_adapter_test.agent":a,module_name:module}):
            spec.loader.exec_module(module)
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        menu=Menu(self.cats,settings=SET)
        agent=module.IndependentAgent(NS(),"entry",menu,"fallback",self.runtime,
                    reader_factory=lambda _:self.reader,clock=lambda:NOW)
        conv.async_get_agent=lambda *_:self.fail("unexpected AI agent lookup")
        async def ask(text):
            u=NS(text=text,conversation_id="lease",context=NS(user_id=None),device_id=None,
                 satellite_id=None,language="zh-CN",extra_system_prompt=None)
            response=(await agent.async_process(u)).response
            return response.speech,response.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
        key=(None,None,None,"lease")
        self.assertEqual((await ask("水费余额是多少"))[1]["route"],"native")
        self.assertIn(key,menu.followups.contexts)
        original=agent._request_environment
        started=asyncio.Event()
        release=asyncio.Event()
        async def delayed(u):
            if u.text=="exit":
                started.set()
                await release.wait()
            return await original(u)
        agent._request_environment=delayed
        task=asyncio.create_task(ask("exit"))
        try:
            await asyncio.wait_for(started.wait(),5)
            self.assertNotIn(key,menu.followups.contexts)
            speech,ev=await ask("上月呢")
            self.assertIn(ev["route"],("local_reply","guard"))
            self.assertFalse(ev["capabilities"])
            self.assertIn("请重新说明要查询的内容",speech)
        finally:
            release.set()
            await task
        self.assertNotIn(key,menu.followups.contexts)
        self.assertEqual((await ask("水费余额是多少"))[1]["route"],"native")
        async def failing(u):
            raise module.SessionUnavailable()
        agent._request_environment=failing
        await ask("exit")
        self.assertNotIn(key,menu.followups.contexts)
        agent._request_environment=original
        self.assertFalse((await ask("上月呢"))[1]["capabilities"])
        conv.async_converse.assert_not_awaited()

    async def test_beta_performance_history_and_native_failure_classification(self):
        from nexora_menu_test.performance import Performance,collect,phase
        performance=Performance()
        with collect(performance):
            session=await self.runtime.session(NOW)
            with phase("native_execute"):
                result=await self.dispatch("utility.electric.j.history.day.h_day_yesterday",session=session)
            self.assertIsNone(result.error)
            cap=self.menu.capabilities["utility.water.balance"]
            result=await self.runtime.execute(session,{**cap,"read_only":False},self.menu._query(cap["id"],{}),self.reader,Response,"zh-CN",current=lambda:True)
            self.assertIsNotNone(result.error)
        snapshot=performance.snapshot()
        for stage in ("profile","recognizer_index","availability","history_read","native_execute"):
            self.assertEqual(snapshot["stages"][stage+":completed"]["count"],1)
        self.assertEqual(snapshot["failures"],{"native_exception":1})
        self.assertNotIn("1234",json.dumps(snapshot))

    async def _rc_lifecycle_agent(self):
        a,conv,it=load_adapter()
        module_name="nexora_adapter_test.independent_agent"
        spec=importlib.util.spec_from_file_location(module_name,BASE/"independent_agent.py")
        module=importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules,{"nexora_adapter_test.agent":a,module_name:module}):
            spec.loader.exec_module(module)
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        menu=Menu(self.cats,settings=SET)
        agent=module.IndependentAgent(NS(),"entry",menu,"fallback",self.runtime,
                    reader_factory=lambda _:self.reader,clock=lambda:NOW)
        def utterance(text,cid="lifecycle"):
            return NS(text=text,conversation_id=cid,context=NS(user_id=None),device_id=None,
                satellite_id=None,language="zh-CN",extra_system_prompt=None)
        return agent,conv,utterance

    async def test_rc_unload_cancels_owned_profile_request_and_clears_sessions(self):
        import asyncio
        agent,conv,u=await self._rc_lifecycle_agent()
        await agent.async_process(u("help"))
        await agent.async_process(u("水费余额是多少"))
        key=(None,None,None,"lifecycle")
        agent.ai_sessions.reserve(key)
        agent.ai_sessions.complete(key,"remote")
        agent.ai_sessions.release(key)
        started=asyncio.Event()
        cancelled=asyncio.Event()
        async def blocked(**kwargs):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
        self.editor.async_profiles=blocked
        task=asyncio.create_task(agent.async_process(u("水费余额是多少")))
        await asyncio.wait_for(started.wait(),5)
        await agent.async_close()
        result=await asyncio.wait_for(task,5)
        self.assertTrue(cancelled.is_set())
        self.assertIn("配置已更新",result.response.speech)
        self.assertEqual(result.conversation_id,"lifecycle")
        self.assertEqual(result.response.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]["route"],"local_reply")
        self.assertFalse(agent._requests)
        self.assertFalse(agent.menu.sessions)
        self.assertFalse(agent.menu.followups.contexts)
        self.assertFalse(agent.menu.followups.clarifications)
        self.assertFalse(agent.menu.followups.generations)
        self.assertFalse(agent.query_context.entries)
        self.assertFalse(agent.ai_sessions.sessions)
        self.assertFalse(agent.ai_sessions.active)
        await agent.async_close()
        result=await agent.async_process(u("help"))
        self.assertIn("配置已更新",result.response.speech)
        self.assertFalse(agent._requests)
        self.assertFalse(agent.menu.followups.generations)

    async def test_rc_unload_discards_late_ai_reply_and_preserves_caller(self):
        import asyncio
        agent,conv,u=await self._rc_lifecycle_agent()
        conv.async_get_agent=lambda *_:object()
        started=asyncio.Event()
        cancelled=asyncio.Event()
        async def late(*args,**kwargs):
            started.set()
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                cancelled.set()
                response=Response(language="zh-CN")
                response.async_set_speech("late reply")
                return NS(response=response,conversation_id="remote")
        conv.async_converse=late
        task=asyncio.create_task(agent.async_process(u("什么是光合作用")))
        await asyncio.wait_for(started.wait(),5)
        await agent.async_close()
        result=await asyncio.wait_for(task,5)
        self.assertTrue(cancelled.is_set())
        self.assertIn("配置已更新",result.response.speech)
        self.assertNotIn("late reply",result.response.speech)
        self.assertFalse(agent.ai_sessions.sessions)
        self.assertFalse(agent.ai_sessions.active)
        self.assertFalse(agent._requests)

    async def test_rc_caller_cancellation_propagates_without_closing_agent(self):
        import asyncio
        agent,conv,u=await self._rc_lifecycle_agent()
        original=self.editor.async_profiles
        started=asyncio.Event()
        cancelled=asyncio.Event()
        async def blocked(**kwargs):
            started.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
        self.editor.async_profiles=blocked
        task=asyncio.create_task(agent.async_process(u("水费余额是多少")))
        await asyncio.wait_for(started.wait(),5)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(cancelled.is_set())
        self.assertFalse(agent._requests)
        self.assertFalse(self.runtime.closed)
        self.editor.async_profiles=original
        result=await agent.async_process(u("水费余额是多少"))
        self.assertIn("93.92",result.response.speech)

    async def test_rc1_dynamic_fixture_alias_collision_never_resolves_by_visibility(self):
        # The configured name conflicts with a built-in alias. The second
        # fixture is on/off only, so brightness is hidden for that candidate.
        second=group("lights.living_spot",{"light":["light.b"]},name="客厅吸顶灯")
        self.editor.storage.snapshot=snap(*self.b.bindings,second)
        from dataclasses import replace
        self.inventory=all_inventory(self.editor.storage.snapshot.bindings)
        # The inventory, not the later entity reader, supplies the
        # authoritative capability metadata used during projection.
        self.inventory=replace(self.inventory,entities=tuple(
            replace(e,color_modes=frozenset({"onoff"})) if e.ref.entity_id=="light.b" else e
            for e in self.inventory.entities))
        self.reader.values["light.b"]=("on",{"supported_color_modes":["onoff"]})
        agent,conv,u=await self._rc_lifecycle_agent()
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        agent.menu.install_scene_layout(layout.build_layout(agent.menu))
        conv.async_converse=AsyncMock(side_effect=AssertionError("ambiguous fixture delegated"))
        session=await self.runtime.session(NOW)
        self.assertNotEqual(session.assessments["lights.fixtures.living_ceiling.brightness"].status,"hidden")
        self.assertEqual(session.assessments["lights.fixtures.living_spot.brightness"].status,"hidden")
        for text in ("客厅吸顶灯亮度多少","客厅吸顶灯开着吗"):
            with self.subTest(text=text):
                self.assertEqual(session.recognizer.recognize(text,NOW.date()).status,"ambiguous")
                self.reader.calls.clear()
                result=(await agent.async_process(u(text))).response
                evidence=result.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
                self.assertEqual(evidence["route"],"guard")
                self.assertFalse(evidence["capabilities"])
                self.assertIn("请明确要查询的对象及指标",result.speech)
                self.assertFalse(self.reader.calls)
        # Another exact name still resolves the intended fixture.
        result=(await agent.async_process(u("测试灯具开着吗"))).response
        self.assertIn("已关闭",result.speech)
        self.assertEqual(result.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]["capabilities"],
                         [{"id":"lights.fixtures.living_ceiling.single_state","status":"completed"}])
        conv.async_converse.assert_not_awaited()

    async def test_rc1_account_alias_collision_clears_prior_focus_and_blocks_fallback(self):
        # NFKC/casefold equivalent names plus a built-in account collision.
        accounts=(group("utility.e.j",{"balance":["sensor.east"]},name="宅Ａ"),
                  group("utility.e.l",{"balance":["sensor.west"]},name="宅a"))
        self.editor.storage.snapshot=snap(*self.b.bindings,*accounts)
        self.inventory=all_inventory(self.editor.storage.snapshot.bindings)
        self.reader.values.update({"sensor.east":("75.46",{}),"sensor.west":("83.20",{})})
        agent,conv,u=await self._rc_lifecycle_agent()
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        agent.menu.install_scene_layout(layout.build_layout(agent.menu))
        conv.async_converse=AsyncMock(side_effect=AssertionError("ambiguous account delegated"))
        for text in ("宅Ａ电费余额","宅a电费余额","宅a年度电费"):
            with self.subTest(text=text):
                result=(await agent.async_process(u("主账户电费余额"))).response
                self.assertIn("75.46",result.speech)
                self.reader.calls.clear()
                result=(await agent.async_process(u(text))).response
                evidence=result.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
                self.assertEqual(evidence["route"],"guard")
                self.assertFalse(evidence["capabilities"])
                self.assertIn("请明确要查询的对象及指标",result.speech)
                self.assertFalse(self.reader.calls)
                result=(await agent.async_process(u("另一个账户呢"))).response
                evidence=result.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
                self.assertFalse(evidence["capabilities"])
                self.assertFalse(self.reader.calls)
        # Explicit built-in label is not ambiguous in this binding set.
        result=(await agent.async_process(u("第二账户电费余额"))).response
        self.assertIn("83.20",result.speech)
        conv.async_converse.assert_not_awaited()

    async def test_rc1_relative_day_repeat_across_midnight_never_reads_new_day(self):
        from datetime import timedelta
        agent,conv,u=await self._rc_lifecycle_agent()
        conv.async_converse=AsyncMock(side_effect=AssertionError("relative repeat delegated"))
        # The existing source fixture contains yesterday's actual record.
        result=(await agent.async_process(u("昨天用了多少度电"))).response
        self.assertIn("3度",result.speech)
        self.sgcc.assert_awaited_once_with("1234")
        agent.clock=lambda:NOW+timedelta(days=1)
        self.sgcc.reset_mock()
        self.reader.calls.clear()
        result=(await agent.async_process(u("再查一次"))).response
        evidence=result.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
        self.assertIn("账期已变化",result.speech)
        self.assertFalse(evidence["capabilities"])
        self.sgcc.assert_not_awaited()
        self.assertFalse(self.reader.calls)
        conv.async_converse.assert_not_awaited()

    async def test_rc1_explicit_leap_day_and_new_period_after_year_rollover(self):
        # Synthetic dates, no real household data or clock changes.
        from datetime import datetime,timezone
        self.sgcc.return_value={"daily":[{"period":"2024-02-29","usage":3},
                                        {"period":"2026-12-31","usage":7}],
                                "monthly":[]}
        agent,conv,u=await self._rc_lifecycle_agent()
        conv.async_converse=AsyncMock(side_effect=AssertionError("calendar query delegated"))
        agent.clock=lambda:datetime(2026,12,31,23,59,tzinfo=timezone.utc)
        async def ask(text,expected,value):
            result=(await agent.async_process(u(text))).response
            evidence=result.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
            self.assertEqual(evidence["route"],"native",(text,result.speech))
            self.assertEqual(evidence["capabilities"],[{"id":expected,"status":"completed"}])
            self.assertIn(value,result.speech)
        cid="utility.electric.j.history.day.h_day_explicit"
        await ask("2024年2月29日用了多少度电",cid,"3度")
        agent.clock=lambda:datetime(2027,1,1,0,1,tzinfo=timezone.utc)
        await ask("再查一次",cid,"3度")
        await ask("那2026年12月31日呢",cid,"7度")
        for text in ("2025年2月29日用了多少度电","2027年1月2日用了多少度电"):
            self.sgcc.reset_mock()
            self.reader.calls.clear()
            result=(await agent.async_process(u(text))).response
            evidence=result.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
            self.assertIn("日期",result.speech)
            self.assertFalse(evidence["capabilities"])
            self.sgcc.assert_not_awaited()
            self.assertFalse(self.reader.calls)
        conv.async_converse.assert_not_awaited()
