"""Adapter contract tests with minimal Home Assistant doubles, not runtime tests."""
import asyncio
import importlib.util
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch
import sys
from datetime import datetime

class Handler:
    def __init__(self, name="LuxeUtilityQuery", config=None):
        self.intent_type=name
        self.config={"speech":{}} if config is None else config

class Response:
    def __init__(self,language):
        self.speech=""
        self.extra_data=None
    def async_set_speech(self,text,extra_data=None):
        self.speech=text
        self.extra_data=extra_data
    def as_dict(self):
        plain={"speech":self.speech}
        if self.extra_data is not None:
            plain["extra_data"]=self.extra_data
        return {"response_type":"action_done","speech":{"plain":plain}}

def load_adapter(*,with_intent_script=True):
    modules={n:ModuleType(n) for n in ("homeassistant","homeassistant.components","homeassistant.components.conversation","homeassistant.components.intent_script","homeassistant.components.intent_script.helpers","homeassistant.helpers","homeassistant.helpers.intent","homeassistant.util","homeassistant.util.dt")}
    conv=modules["homeassistant.components.conversation"]
    conv.AbstractConversationAgent=object
    conv.ConversationInput=lambda **kw:SimpleNamespace(**kw)
    conv.ConversationResult=lambda **kw:SimpleNamespace(**kw)
    conv.async_get_agent=lambda *a:None
    conv.async_converse=AsyncMock()
    it=modules["homeassistant.helpers.intent"]
    it.async_get=lambda hass:[]
    it.IntentResponse=Response
    it.async_handle=AsyncMock()
    modules["homeassistant.components.intent_script.helpers"].ScriptIntentHandler=Handler
    modules["homeassistant.util.dt"].now=lambda:datetime(2026,11,27)
    for n,m in modules.items():
        if "." in n:
            parent,key=n.rsplit(".",1)
            setattr(modules[parent],key,m)
    from legacy_reference_loader import install,REFERENCE
    install()
    base=Path(__file__).resolve().parents[1]/"custom_components/nexora"
    pkg=ModuleType("nexora_adapter_test")
    pkg.__path__=[str(base)]
    sys.modules[pkg.__name__]=pkg
    spec=importlib.util.spec_from_file_location("nexora_adapter_test.agent",base/"agent.py")
    adapter=importlib.util.module_from_spec(spec)
    if not with_intent_script:
        # Simulate the optional integration being entirely absent, rather
        # than merely having no registered handlers.
        modules["homeassistant.components.intent_script"]=None
        modules["homeassistant.components.intent_script.helpers"]=None
        delattr(modules["homeassistant.components"],"intent_script")
    with patch.dict(sys.modules,{**modules,"nexora_adapter_test.agent":adapter}):
        spec.loader.exec_module(adapter)
        if with_intent_script:
            legacy_spec=importlib.util.spec_from_file_location("nexora_adapter_test.legacy_agent",REFERENCE/"legacy_agent.py")
            legacy=importlib.util.module_from_spec(legacy_spec)
            legacy_spec.loader.exec_module(legacy)
            # Keep the test adapter's convenience interface, not a runtime
            # import from the shared router to the compatibility backend.
            adapter.NexoraAgent=legacy.NexoraAgent
            from nexora_adapter_test.intent_executor import _slot_equal,_slots_match
            adapter._slot_equal=_slot_equal
            adapter._slots_match=_slots_match
    return adapter,conv,it

class Tests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.a,self.conv,self.it=load_adapter()
        self.h=Handler()
        self.it.async_get=lambda hass:[self.h]
        self.it.async_handle=AsyncMock(return_value=Response("zh-CN"))
        self.slots={"utility_kind":"w","utility_metric":"balance","luxe_utility_property":"j"}
        self.result=SimpleNamespace(intent=SimpleNamespace(name="LuxeUtilityQuery"),unmatched_entities=[],entities_list=[SimpleNamespace(name=k,value=v) for k,v in self.slots.items()])
        self.native=SimpleNamespace(_trigger_intents_config={"intents":{}},async_recognize_intent=AsyncMock(return_value=self.result))
        self.fallback=object()
        self.conv.async_get_agent=lambda hass,aid:self.native if aid=="conversation.home_assistant" else self.fallback
        self.menu=SimpleNamespace(aliases={},followups=SimpleNamespace(clear=lambda *a:None,remember=lambda *a:None,begin=lambda *a:object(),is_current=lambda *a:True,is_followup_message=lambda text:False,take=lambda *a:(None,None),restore=lambda *a:True),sessions={},capabilities={"water":{"id":"water","intent":"LuxeUtilityQuery"}},route=lambda *a,**kw:SimpleNamespace(capability="water",sentence="水费余额是多少",slots=self.slots,text=""))
        self.menu.followups.complete=lambda key,token,cap,*args: self.menu.followups.remember(key,cap)
        self.agent=self.a.NexoraAgent(object(),"entry",self.menu,"fallback")
        self.u=SimpleNamespace(text="1",conversation_id="test",context=SimpleNamespace(user_id="u"),device_id=None,satellite_id=None,language="zh-CN",extra_system_prompt="p")
        self.agent.resolver.replace_targets("zh-CN",{})
    async def test_request_navigation_survives_environment_override(self):
        # Independent mode overrides environment preparation; navigation
        # must remain owned by async_process, not a legacy-specific method.
        self.agent._request_environment=AsyncMock(return_value=({"LuxeUtilityQuery"},lambda _:True,lambda _:None))
        self.menu.route=lambda *a,**kw:SimpleNamespace(capability=None,text="菜单")
        self.u.text="help"
        result=await self.agent.async_process(self.u)
        self.assertEqual(result.response.speech,"菜单")
        self.agent._request_environment.assert_awaited_once_with(self.u)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()

    async def test_matching_read_only_query(self):
        r=await self.agent.async_process(self.u)
        self.it.async_handle.assert_awaited_once()
        self.conv.async_converse.assert_not_awaited()
        self.assertEqual(r.conversation_id,"test")
    async def test_mismatched_slots_never_execute(self):
        self.result.entities_list[0].value="g"
        r=await self.agent.async_process(self.u)
        self.assertIn("不一致",r.response.speech)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()
    async def test_trigger_registry_blocks(self):
        self.native._trigger_intents_config={"intents":{"trigger":{}}}
        r=await self.agent.async_process(self.u)
        self.assertIn("严格识别不可用",r.response.speech)
        self.it.async_handle.assert_not_awaited()
    async def test_action_handler_blocks(self):
        self.h.config["action"]={}
        r=await self.agent.async_process(self.u)
        self.assertIn("不可用",r.response.speech)
        self.it.async_handle.assert_not_awaited()
    async def test_changed_handler_blocks(self):
        async def recognize(*a,**kw):
            self.h=Handler()
            return self.result
        self.native.async_recognize_intent=recognize
        r=await self.agent.async_process(self.u)
        self.assertIn("不一致",r.response.speech)
        self.it.async_handle.assert_not_awaited()
    async def test_fallback_context(self):
        self.menu.route=lambda *a,**kw:None
        self.u.text="你好"
        response=Response("zh-CN")
        response.async_set_speech("你好")
        self.conv.async_converse=AsyncMock(return_value=SimpleNamespace(response=response,conversation_id="ai-session"))
        r=await self.agent.async_process(self.u)
        self.assertEqual(r.conversation_id,"test")
        self.assertIsNone(self.conv.async_converse.call_args.kwargs["conversation_id"])
        self.assertIn("p",self.conv.async_converse.call_args.kwargs["extra_system_prompt"])
        self.assertIn("不要推测",self.conv.async_converse.call_args.kwargs["extra_system_prompt"])
        await self.agent.async_process(self.u)
        self.assertEqual(self.conv.async_converse.call_args.kwargs["conversation_id"],"ai-session")
        self.u.conversation_id="other"
        await self.agent.async_process(self.u)
        self.assertIsNone(self.conv.async_converse.call_args.kwargs["conversation_id"])
    def test_numeric_slots(self):
        self.assertTrue(self.a._slot_equal(2024.0,2024))
        self.assertFalse(self.a._slot_equal(True,1))
        self.assertFalse(self.a._slot_equal("l","j"))

    def test_native_light_slots(self):
        expected={"light_query":"single_state"}
        native={"luxe_light_id":"light"}
        self.assertTrue(self.a._slots_match({**expected,"luxe_light_id":"light.example"},expected,native))
        self.assertFalse(self.a._slots_match({**expected,"luxe_light_id":"switch.example"},expected,native))
        self.assertFalse(self.a._slots_match({**expected,"luxe_light_id":"light.example","unexpected":"x"},expected,native))
        self.assertFalse(self.a._slots_match({"light_query":"brightness","luxe_light_id":"light.example"},expected,native))
        self.assertFalse(self.a._slots_match(expected,expected,native))
    async def test_native_light_dispatch(self):
        self.h=Handler("LuxeLightQuery")
        self.menu.capabilities["water"]={"id":"water","category":"lights.fixture","intent":"LuxeLightQuery","native_slots":{"luxe_light_id":"light"}}
        self.slots={"light_query":"single_state"}
        self.result.intent.name="LuxeLightQuery"
        self.result.entities_list=[SimpleNamespace(name="light_query",value="single_state"),SimpleNamespace(name="luxe_light_id",value="light.example")]
        await self.agent.async_process(self.u)
        self.it.async_handle.assert_awaited_once()
        self.assertEqual(self.it.async_handle.call_args.args[3]["luxe_light_id"]["value"],"light.example")

    async def test_context_remember_only_success(self):
        remembered=[]
        self.menu.followups.remember=lambda *args:remembered.append(args)
        await self.agent.async_process(self.u)
        self.assertEqual(len(remembered),1)
        self.it.async_handle.return_value=SimpleNamespace(as_dict=lambda:{"response_type":"error"})
        await self.agent.async_process(self.u)
        self.assertEqual(len(remembered),1)
    async def test_changed_native_target_blocks(self):
        self.h=Handler("LuxeLightQuery")
        self.menu.capabilities["water"]={"id":"water","category":"lights.fixture","intent":"LuxeLightQuery","native_slots":{"luxe_light_id":"light"}}
        self.slots={"light_query":"single_state"}
        self.result.intent.name="LuxeLightQuery"
        self.result.entities_list=[SimpleNamespace(name="light_query",value="single_state"),SimpleNamespace(name="luxe_light_id",value="light.new")]
        self.agent.resolver.replace_targets("zh-CN",{"lights.fixture":"light.old"})
        r=await self.agent.async_process(self.u)
        self.assertIn("目标已变化",r.response.speech)
        self.it.async_handle.assert_not_awaited()

    async def test_lazy_mapping_only_recognizes(self):
        cap={"id":"fixture","category":"lights.fixture","intent":"LuxeLightQuery","sentence":"测试灯状态如何","slots":{"light_query":"single_state"},"native_slots":{"luxe_light_id":"light"}}
        self.menu.capabilities={"fixture":cap}
        self.result.intent.name="LuxeLightQuery"
        self.result.entities_list=[SimpleNamespace(name="light_query",value="single_state"),SimpleNamespace(name="luxe_light_id",value="light.example")]
        self.agent.resolver.invalidate()
        await self.agent._prepare_capabilities(self.u,{"LuxeLightQuery"})
        self.assertEqual(self.agent.resolver.targets,{"lights.fixture":"light.example"})
        self.it.async_handle.assert_not_awaited()
        await self.agent._prepare_capabilities(self.u,{"LuxeLightQuery"})
        self.native.async_recognize_intent.assert_awaited_once()

    async def test_local_reply_does_not_execute_or_fallback(self):
        self.menu.route=lambda *a,**kw:SimpleNamespace(capability=None,text="菜单")
        r=await self.agent.async_process(self.u)
        self.assertEqual(r.response.speech,"菜单")
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()

    async def test_local_execution_exception_never_falls_back(self):
        self.it.async_handle.side_effect=RuntimeError("test")
        r=await self.agent.async_process(self.u)
        self.assertIn("本地查询暂时失败",r.response.speech)
        self.it.async_handle.assert_awaited_once()
        self.conv.async_converse.assert_not_awaited()

    async def test_fallback_only_on_unmatched_route(self):
        self.menu.route=lambda *a,**kw:None
        self.u.text="你好"
        response=Response("zh-CN")
        response.async_set_speech("fallback")
        self.conv.async_converse=AsyncMock(return_value=SimpleNamespace(response=response,conversation_id="ai"))
        self.assertEqual((await self.agent.async_process(self.u)).response.speech,"fallback")
        self.conv.async_converse.assert_awaited_once()
        self.it.async_handle.assert_not_awaited()

    async def test_native_data_gap_is_terminal(self):
        response=Response("zh-CN")
        response.async_set_speech("数据不可用")
        self.it.async_handle.return_value=response
        r=await self.agent.async_process(self.u)
        self.assertEqual(r.response.speech,"数据不可用")
        self.it.async_handle.assert_awaited_once()
        self.conv.async_converse.assert_not_awaited()

    async def test_semantic_query_uses_strict_executor_and_no_fallback(self):
        from importlib import import_module
        SemanticIndex=import_module("nexora_adapter_test.semantic").SemanticIndex
        self.menu.capabilities["water"].update(sentence="水费余额是多少",slots=self.slots)
        self.menu._available=lambda cid,visible:visible(self.menu.capabilities[cid])
        self.menu._query=lambda cid,p:SimpleNamespace(capability=cid,sentence="水费余额是多少",slots=self.slots)
        self.menu.route=lambda *a,**kw:None
        self.agent.semantic=SemanticIndex(self.menu)
        self.u.text="请问水费余额？"
        self.assertIsNotNone(self.agent.semantic.match(self.u.text))
        original=self.native.async_recognize_intent
        async def recognize(u,**kw):
            return None if u.text==self.u.text else await original(u,**kw)
        self.native.async_recognize_intent=recognize
        await self.agent.async_process(self.u)
        self.it.async_handle.assert_awaited_once()
        self.conv.async_converse.assert_not_awaited()

    async def test_semantic_hidden_or_missing_handler_is_terminal(self):
        from importlib import import_module
        SemanticIndex=import_module("nexora_adapter_test.semantic").SemanticIndex
        self.menu.capabilities["water"].update(sentence="水费余额是多少",slots=self.slots)
        self.menu._available=lambda cid,visible:visible(self.menu.capabilities[cid])
        self.menu.route=lambda *a,**kw:None
        self.agent.semantic=SemanticIndex(self.menu)
        self.u.text="水费余额"
        self.h.config["action"]={}
        r=await self.agent.async_process(self.u)
        self.assertIn("不可用",r.response.speech)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()

    async def test_unmatched_live_queries_blocked_before_ai(self):
        self.menu.route=lambda *a,**kw:None
        for text in ("阳台光照传感器是不是坏了","我家还剩多少钱","sensor.foo","主卧空调当前状态","爸爸现在在家吗"):
            self.u.text=text
            r=await self.agent.async_process(self.u)
            self.assertIn("无法确认",r.response.speech)
        self.conv.async_converse.assert_not_awaited()
        self.it.async_handle.assert_not_awaited()
        self.assertEqual(self.agent.diagnostics_snapshot()["guard:blocked"]["count"],5)

    async def test_ai_timeout_releases_session_and_never_retries(self):
        self.menu.route=lambda *a,**kw:None
        self.u.text="讲个故事"
        self.agent.ai_timeout=0.01
        async def slow(*args,**kw):
            await asyncio.sleep(10)
        self.conv.async_converse=AsyncMock(side_effect=slow)
        r=await self.agent.async_process(self.u)
        self.assertIn("超时",r.response.speech)
        self.conv.async_converse.assert_awaited_once()
        self.assertFalse(self.agent.ai_sessions.active)
        self.assertFalse(self.agent.ai_sessions.sessions)
        self.assertEqual(self.agent.diagnostics_snapshot()["ai:timeout"]["count"],1)

    async def test_ai_error_never_replays(self):
        self.menu.route=lambda *a,**kw:None
        self.u.text="讲个故事"
        self.conv.async_converse=AsyncMock(side_effect=RuntimeError("test"))
        r=await self.agent.async_process(self.u)
        self.assertIn("暂时不可用",r.response.speech)
        self.conv.async_converse.assert_awaited_once()
        self.assertFalse(self.agent.ai_sessions.active)

    async def test_ai_busy_does_not_block_menu_or_overwrite_local_context(self):
        self.menu.route=lambda *a,**kw:None if a[1]=="讲个故事" else SimpleNamespace(capability="water",sentence="水费余额是多少",slots=self.slots,text="")
        self.u.text="讲个故事"
        started=asyncio.Event()
        release=asyncio.Event()
        async def slow(*args,**kw):
            started.set()
            await release.wait()
            return SimpleNamespace(response=Response("zh-CN"),conversation_id="ai")
        self.conv.async_converse=AsyncMock(side_effect=slow)
        task=asyncio.create_task(self.agent.async_process(self.u))
        try:
            await asyncio.wait_for(started.wait(),timeout=5)
        except BaseException:
            if task.done():
                await task
            else:
                task.cancel()
                await asyncio.gather(task,return_exceptions=True)
            raise
        try:
            r=await self.agent.async_process(self.u)
            self.assertIn("正在处理",r.response.speech)
            self.u.text="1"
            remembered=[]
            self.menu.followups.remember=lambda *args:remembered.append(args)
            await self.agent.async_process(self.u)
            self.assertEqual(len(remembered),1)
        finally:
            release.set()
            await task
        self.assertEqual(len(remembered),1)
        self.conv.async_converse.assert_awaited_once()

    async def test_guard_preserves_registered_exact_parameter_query(self):
        self.menu.route=lambda *a,**kw:None
        self.u.text="2024年3月1日用了多少度电"
        cap={"id":"water","intent":"LuxeUtilityQuery","sentence":"{year}年{month}月{day}日用了多少度电","parameter":"date",
             "parameter_slots":{"year":"y","month":"m","day":"d"},
             "slots":{"utility_kind":"e","utility_metric":"h_day"}}
        self.menu.capabilities={"water":cap}
        self.slots={**cap["slots"],"y":2024,"m":3,"d":1}
        self.result.entities_list=[SimpleNamespace(name=k,value=v) for k,v in self.slots.items()]
        self.menu._available=lambda cid,visible:visible(cap)
        self.menu._query=lambda cid,p:SimpleNamespace(capability=cid,sentence=self.u.text,slots=self.slots)
        await self.agent.async_process(self.u)
        self.it.async_handle.assert_awaited_once()
        self.conv.async_converse.assert_not_awaited()

    async def test_guard_preserves_native_fixed_slot_synonym(self):
        self.menu.route=lambda *a,**kw:None
        self.u.text="想查一下家里的水费余额"
        cap={"id":"water","intent":"LuxeUtilityQuery","sentence":"水费余额是多少","slots":self.slots}
        self.menu.capabilities={"water":cap}
        self.menu._available=lambda cid,visible:visible(cap)
        self.menu._query=lambda cid,p:SimpleNamespace(capability=cid,sentence=cap["sentence"],slots=self.slots)
        await self.agent.async_process(self.u)
        self.it.async_handle.assert_awaited_once()
        self.conv.async_converse.assert_not_awaited()

    def test_ai_duplicate_backend_session_id_is_not_reused(self):
        from importlib import import_module
        AIConversations=import_module("nexora_adapter_test.fallback").AIConversations
        now=[0]
        sessions=AIConversations(clock=lambda:now[0],ttl=30,max_sessions=2)
        sessions.complete("a","same")
        sessions.complete("b","same")
        self.assertFalse(sessions.sessions)
        sessions.complete("c","same")
        self.assertFalse(sessions.sessions)
        self.assertEqual(sessions.reserve("a"),(True,None))
        sessions.release("a")
        now[0]=31
        self.assertEqual(sessions.reserve("b"),(True,None))
        self.assertFalse(sessions.rejected_ids)
        sessions.release("b")

    def test_no_transport_private_protocol(self):
        for name in ("menu_protocol_version","context_protocol_version","semantic_protocol_version",
                     "guard_protocol_version","begin_fast_context","finish_fast_context",
                     "async_process_menu","async_process_semantic","async_process_guarded"):
            self.assertFalse(hasattr(self.agent,name),name)
        self.assertTrue(callable(self.agent.async_process))

    async def test_general_questions_and_controls_delegate_without_local_execution(self):
        self.menu.route=lambda *a,**kw:None
        self.native.async_recognize_intent.return_value=None
        self.conv.async_converse=AsyncMock(return_value=SimpleNamespace(response=Response("zh-CN"),conversation_id="ai"))
        for text in ("洗衣机怎么清洁","空调如何省电","介绍一下 Home Assistant",
                     "给爸爸写一段生日祝福","帮我设置一个学习计划","关闭客厅灯","什么是光照度"):
            with self.subTest(text=text):
                self.u.text=text
                await self.agent.async_process(self.u)
        self.assertEqual(self.conv.async_converse.await_count,7)
        self.it.async_handle.assert_not_awaited()

    async def test_native_semantic_conflict_is_terminal(self):
        from importlib import import_module
        SemanticIndex=import_module("nexora_adapter_test.semantic").SemanticIndex
        self.menu.route=lambda *a,**kw:None
        other={**self.slots,"utility_kind":"g"}
        self.menu.capabilities={
            "water":{"id":"water","intent":"LuxeUtilityQuery","sentence":"水费余额是多少","slots":self.slots},
            "gas":{"id":"gas","intent":"LuxeUtilityQuery","sentence":"燃气费余额是多少","slots":other}}
        self.menu._available=lambda cid,visible:visible(self.menu.capabilities[cid])
        self.menu._query=lambda cid,p:SimpleNamespace(capability=cid,sentence=self.menu.capabilities[cid]["sentence"],slots=self.menu.capabilities[cid]["slots"])
        self.agent.semantic=SemanticIndex(self.menu)
        self.u.text="水费余额"
        self.result.entities_list=[SimpleNamespace(name=k,value=v) for k,v in other.items()]
        r=await self.agent.async_process(self.u)
        self.assertIn("参数不一致",r.response.speech)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()
        self.result.entities_list=[SimpleNamespace(name=k,value=v) for k,v in self.slots.items()]
        await self.agent.async_process(self.u)
        self.it.async_handle.assert_awaited_once()
        self.assertEqual(self.agent.diagnostics_snapshot()["local_native:completed"]["count"],1)

    async def test_native_non_household_synonym_is_not_sent_to_ai(self):
        self.menu.route=lambda *a,**kw:None
        self.u.text="查一下余额"
        cap={"id":"water","intent":"LuxeUtilityQuery","sentence":"水费余额是多少","slots":self.slots}
        self.menu.capabilities={"water":cap}
        self.menu._available=lambda cid,visible:visible(cap)
        self.menu._query=lambda cid,p:SimpleNamespace(capability=cid,sentence=cap["sentence"],slots=self.slots)
        await self.agent.async_process(self.u)
        self.it.async_handle.assert_awaited_once()
        self.conv.async_converse.assert_not_awaited()

    async def test_native_light_synonym_initializes_mapping(self):
        self.menu.route=lambda *a,**kw:None
        self.h=Handler("LuxeLightQuery")
        self.u.text="那盏灯亮着没"
        slots={"light_query":"single_state"}
        cap={"id":"fixture","category":"lights.fixture","intent":"LuxeLightQuery","sentence":"测试灯状态如何","slots":slots,"native_slots":{"luxe_light_id":"light"}}
        self.menu.capabilities={"fixture":cap}
        self.result.intent.name="LuxeLightQuery"
        self.result.entities_list=[SimpleNamespace(name=k,value=v) for k,v in {**slots,"luxe_light_id":"light.example"}.items()]
        self.menu._available=lambda cid,visible:visible(cap)
        self.menu._query=lambda cid,p:SimpleNamespace(capability=cid,sentence=cap["sentence"],slots=slots)
        self.agent.resolver.invalidate()
        await self.agent.async_process(self.u)
        self.assertEqual(self.agent.resolver.targets["lights.fixture"],"light.example")
        self.it.async_handle.assert_awaited_once()
        self.conv.async_converse.assert_not_awaited()

    async def test_independent_dialog_cancels_pending_date_prompt(self):
        import json
        from importlib import import_module
        Menu=import_module("nexora_adapter_test.menu").Menu
        directory=Path(__file__).resolve().parents[1]/"custom_components/nexora/catalogs"
        menu=Menu([json.loads(p.read_text()) for p in sorted(directory.glob("*.json"))])
        self.agent=self.a.NexoraAgent(object(),"entry",menu,"fallback")
        key=("u",None,None,"test")
        menu.route(key,"help")
        menu.route(key,"1.1.1.2.1.4")
        self.assertIsNotNone(menu.sessions[key].pending)
        self.native.async_recognize_intent.return_value=None
        self.u.text="讲个故事"
        self.conv.async_converse=AsyncMock(return_value=SimpleNamespace(response=Response("zh-CN"),conversation_id="ai"))
        await self.agent.async_process(self.u)
        self.assertIsNone(menu.sessions[key].pending)
        self.conv.async_converse.assert_awaited_once()
        self.it.async_handle.assert_not_awaited()

    async def test_colloquial_gas_balance_routes_through_strict_executor(self):
        from importlib import import_module
        SemanticIndex=import_module("nexora_adapter_test.semantic").SemanticIndex
        cid="utility.gas.basic.balance"
        slots={"utility_kind":"g","utility_metric":"balance","luxe_utility_property":"j"}
        cap={"id":cid,"intent":"LuxeUtilityQuery","sentence":"燃气费余额","slots":slots}
        self.menu.capabilities={cid:cap}
        self.menu._available=lambda c,visible:visible(cap)
        self.menu._query=lambda c,p:SimpleNamespace(capability=c,sentence=cap["sentence"],slots=slots)
        self.menu.route=lambda *a,**kw:None
        self.agent.semantic=SemanticIndex(self.menu)
        self.u.text="燃气剩多少"
        self.result.entities_list=[SimpleNamespace(name=k,value=v) for k,v in slots.items()]
        async def recognize(u,**kw):
            return self.result if u.text==cap["sentence"] else None
        self.native.async_recognize_intent=AsyncMock(side_effect=recognize)
        await self.agent.async_process(self.u)
        self.it.async_handle.assert_awaited_once()
        self.assertEqual(self.it.async_handle.call_args.args[3]["utility_metric"]["value"],"balance")
        self.conv.async_converse.assert_not_awaited()
        self.assertEqual(self.agent.diagnostics_snapshot()["local_semantic:completed"]["count"],1)

    async def test_composed_query_invalid_native_slots_never_falls_back(self):
        from importlib import import_module
        SemanticIndex=import_module("nexora_adapter_test.semantic").SemanticIndex
        cid="utility.gas.basic.balance"
        cap={"id":cid,"intent":"LuxeUtilityQuery","sentence":"燃气费余额","slots":{"utility_kind":"g","utility_metric":"balance","luxe_utility_property":"j"}}
        self.menu.capabilities={cid:cap}
        self.menu._available=lambda c,visible:visible(cap)
        self.menu._query=lambda c,p:SimpleNamespace(capability=c,sentence=cap["sentence"],slots=cap["slots"])
        self.menu.route=lambda *a,**kw:None
        self.agent.semantic=SemanticIndex(self.menu)
        self.u.text="燃气剩多少"
        async def recognize(u,**kw):
            return self.result if u.text==cap["sentence"] else None
        self.native.async_recognize_intent=AsyncMock(side_effect=recognize)
        r=await self.agent.async_process(self.u)
        self.assertIn("不一致",r.response.speech)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()

    async def test_dynamic_spoken_date_strict_dispatch(self):
        from importlib import import_module
        SemanticIndex=import_module("nexora_adapter_test.semantic").SemanticIndex
        cid="utility.electric.j.history.h_month_cost.h_month_cost_last_year"
        cap={"id":cid,"intent":"LuxeUtilityQuery","sentence":"去年{month}月电费是多少",
             "slots":{"utility_kind":"e","utility_metric":"h_month_cost","luxe_utility_property":"j","utility_period":"last_year"},
             "parameter":"month","parameter_slots":{"month":"luxe_utility_month"},"parameter_year_offset":-1}
        self.menu.capabilities={cid:cap}
        self.menu._available=lambda c,visible:visible(cap)
        self.menu._query=lambda c,p:SimpleNamespace(capability=c,sentence=cap["sentence"].format(**p),
                slots={**cap["slots"],"luxe_utility_month":p["month"]})
        self.menu.route=lambda *a,**kw:None
        self.agent.semantic=SemanticIndex(self.menu)
        self.u.text="去年三月份电费花了多少钱"
        slots={**cap["slots"],"luxe_utility_month":3}
        self.result.entities_list=[SimpleNamespace(name=k,value=v) for k,v in slots.items()]
        async def recognize(u,**kw):
            return self.result if u.text=="去年3月电费是多少" else None
        self.native.async_recognize_intent=AsyncMock(side_effect=recognize)
        await self.agent.async_process(self.u)
        self.it.async_handle.assert_awaited_once()
        self.assertEqual(self.it.async_handle.call_args.args[3]["luxe_utility_month"]["value"],3)
        self.conv.async_converse.assert_not_awaited()

    async def test_explicit_ambiguity_is_terminal_before_native(self):
        self.menu.route=lambda *a,**kw:None
        for q in ("主卧空调多少度","燃气还剩多少方","大门好了吗","最近7天电费多少"):
            self.u.text=q
            r=await self.agent.async_process(self.u)
            self.assertTrue(r.response.speech)
        self.native.async_recognize_intent.assert_not_awaited()
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()

    async def test_native_date_disagreement_never_executes(self):
        from importlib import import_module
        SemanticIndex=import_module("nexora_adapter_test.semantic").SemanticIndex
        cid="utility.electric.j.history.h_month_cost.h_month_cost_last_year"
        cap={"id":cid,"intent":"LuxeUtilityQuery","sentence":"去年{month}月电费是多少",
             "slots":{"utility_kind":"e","utility_metric":"h_month_cost","luxe_utility_property":"j","utility_period":"last_year"},
             "parameter":"month","parameter_slots":{"month":"luxe_utility_month"},"parameter_year_offset":-1}
        self.menu.capabilities={cid:cap}
        self.menu._available=lambda c,visible:visible(cap)
        self.menu._query=lambda c,p:SimpleNamespace(capability=c,sentence=cap["sentence"].format(**p),
            slots={**cap["slots"],"luxe_utility_month":p["month"]})
        self.menu.route=lambda *a,**kw:None
        self.agent.semantic=SemanticIndex(self.menu)
        self.u.text="去年三月份电费花了多少钱"
        slots={**cap["slots"],"luxe_utility_month":4}
        self.result.entities_list=[SimpleNamespace(name=k,value=v) for k,v in slots.items()]
        r=await self.agent.async_process(self.u)
        self.assertIn("参数不一致",r.response.speech)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()

    async def test_real_menu_scene_and_followup_use_verified_intent(self):
        import json
        from importlib import import_module
        Menu=import_module("nexora_adapter_test.menu").Menu
        directory=Path(__file__).resolve().parents[1]/"custom_components/nexora/catalogs"
        menu=Menu([json.loads(p.read_text()) for p in sorted(directory.glob("*.json"))])
        self.h=Handler("LuxeApplianceQuery")
        self.agent=self.a.NexoraAgent(object(),"entry",menu,"fallback")
        self.agent.resolver.replace_targets("zh-CN",{})
        caps={menu._query(cid,{}).sentence:menu.capabilities[cid] for cid in (
            "appliance.ac.master.target","appliance.ac.master.temp","appliance.ac.secondary.temp")}
        async def recognize(u,**kw):
            cap=caps.get(u.text)
            if not cap:
                return None
            return SimpleNamespace(intent=SimpleNamespace(name=cap["intent"]),unmatched_entities=[],
                entities_list=[SimpleNamespace(name=k,value=v) for k,v in cap["slots"].items()])
        self.native.async_recognize_intent=AsyncMock(side_effect=recognize)
        async def handle(hass,domain,intent,slots,sentence,*args,**kw):
            response=Response("zh-CN")
            response.async_set_speech(sentence+"：测试值。")
            return response
        self.it.async_handle=AsyncMock(side_effect=handle)
        self.u.text="主卧空调多少度"
        r=await self.agent.async_process(self.u)
        self.assertIn("设定温度",r.response.speech)
        self.assertIn("室温",r.response.speech)
        self.assertEqual(self.it.async_handle.await_count,2)
        for query,device,metric in (("设定温度","m","target"),("现在屋里几度","m","temp"),("次卧呢","s","temp")):
            self.u.text=query
            await self.agent.async_process(self.u)
            slots=self.it.async_handle.call_args.args[3]
            self.assertEqual(slots["luxe_appliance_device"]["value"],device)
            self.assertEqual(slots["luxe_appliance_query"]["value"],metric)
        self.assertEqual(self.it.async_handle.await_count,5)
        self.conv.async_converse.assert_not_awaited()

    async def test_cancelled_mixed_and_unmatched_read_never_reach_fallback(self):
        self.menu.route=lambda *a,**kw:None
        self.native.async_recognize_intent.return_value=None
        for text,expected in (("不要查燃气剩多少","已取消"),("燃气余额多少然后关灯","分别发送"),
                              ("关掉客厅灯再查燃气余额","分别发送"),("空调还剩多少","无法确认"),
                              ("灯亮着没","无法确认"),("滤芯还能撑几天","无法确认"),
                              ("调的几度","补充查询对象")):
            with self.subTest(text=text):
                self.u.text=text
                r=await self.agent.async_process(self.u)
                self.assertIn(expected,r.response.speech)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()

    async def test_explicit_control_uses_original_fallback_text(self):
        self.menu.route=lambda *a,**kw:None
        self.conv.async_converse=AsyncMock(return_value=SimpleNamespace(response=Response("zh-CN"),conversation_id="ai"))
        for text in ("关闭客厅灯","把主卧空调调到26度","打开阳台灯"):
            self.u.text=text
            await self.agent.async_process(self.u)
            self.assertEqual(self.conv.async_converse.call_args.kwargs["text"],text)
        self.assertEqual(self.conv.async_converse.await_count,3)
        self.native.async_recognize_intent.assert_not_awaited()
        self.it.async_handle.assert_not_awaited()

    async def test_native_recognized_unregistered_slots_never_fall_back(self):
        self.menu.route=lambda *a,**kw:None
        self.u.text="未登记的同义词"
        self.menu.capabilities={"water":{"id":"water","intent":"LuxeUtilityQuery","sentence":"水费余额是多少","slots":self.slots}}
        self.result.entities_list=[SimpleNamespace(name="unknown",value="x")]
        r=await self.agent.async_process(self.u)
        self.assertIn("未唯一注册",r.response.speech)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()

    async def test_duplicate_native_slots_rejected(self):
        self.result.entities_list.append(SimpleNamespace(name="utility_kind",value="w"))
        r=await self.agent.async_process(self.u)
        self.assertIn("参数重复",r.response.speech)
        self.it.async_handle.assert_not_awaited()
        self.conv.async_converse.assert_not_awaited()

    async def test_invalid_local_response_never_crashes_or_falls_back(self):
        self.it.async_handle.return_value=None
        r=await self.agent.async_process(self.u)
        self.assertIn("未返回有效回复",r.response.speech)
        self.conv.async_converse.assert_not_awaited()
