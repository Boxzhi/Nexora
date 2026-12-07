"""End-to-end independent dispatch matrix with synthetic HA data, no YAML.

These are offline adapter tests, not a running Home Assistant acceptance.
"""
import asyncio
import importlib.util
import json
import sys
import unittest
from collections import Counter
from dataclasses import replace
from types import SimpleNamespace as NS,ModuleType
from unittest.mock import AsyncMock,patch
from test_agent import load_adapter,Response
from test_menu import BASE,SET,mod
from test_v053_menu_regression import INPUTS,PARAMS,path_for
from test_v100_provider_profiles import group,snap,all_inventory
from test_v100_home_foundation import Reader
from test_v100_appliance_parity import STATES,ATTRS
from test_v100_utility_parity import profile as utility_profile
from test_v100_independent import NOW
from home_profiles import profile as home_profile
from nexora_menu_test.discovery import provider_roles as roles
from nexora_menu_test.discovery.provider_profiles import project,catalog
from nexora_menu_test.providers.utilities.history_sources import HistorySources
from nexora_menu_test.providers.utilities.history_audit import config_from_options
from nexora_menu_test.providers.utilities import contract as uc
from nexora_menu_test.providers.home import contract as hc
from nexora_menu_test.independent import IndependentRuntime
from nexora_menu_test.scene_layout import build_layout
from nexora_menu_test.core.bindings import BindingSnapshot

HIDDEN={"home.family.person_grandfather","home.access.door.windows_all"}

def load_independent():
    a,conv,it=load_adapter(with_intent_script=False)
    assert not hasattr(a,"ScriptIntentHandler")
    assert not hasattr(a,"NexoraAgent")
    name="nexora_adapter_test.independent_agent"
    spec=importlib.util.spec_from_file_location(name,BASE/"independent_agent.py")
    module=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,{"nexora_adapter_test.agent":a,name:module}):
        spec.loader.exec_module(module)
    return a,conv,it,module

class NoYamlAcceptance(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        bs=[]
        for i,(cid,g) in enumerate(roles.GROUPS.items()):
            if cid=="home.family.爷爷":continue
            opts=()
            if cid.startswith("home.presence."):opts=(("sensor_kind","es3"),)
            elif cid=="home.utility":opts=(("e1_label","测试账户一电费"),("e2_label","测试账户二电费"))
            raw={r:[domain.split("|")[0]+f".matrix_{i}_{j}"] for j,(r,domain) in enumerate(g.domains)}
            bs.append(group(cid,raw,opts))
        # The old cache roles are used solely to construct independent
        # test data. Remove them from the runtime bindings and registry.
        old=project(snap(*bs),all_inventory(bs))
        ureader=Reader()
        utility_profile(ureader,old.utilities,NOW,"normal")
        cache={k:ureader.values[old.utilities.refs[k].entity_id][1] for k in ("h.j","h.l","h.g")}
        bs=[replace(b,roles=tuple(r for r in b.roles if r.role!="history")) for b in bs]
        self.snapshot=snap(*bs)
        self.inventory=all_inventory(bs)
        self.editor=NS(storage=NS(snapshot=self.snapshot))
        async def profiles(**kw):
            return project(self.editor.storage.snapshot,self.inventory,**kw)
        self.editor.async_profiles=profiles
        self.options={"history_sgcc_primary":"1234","history_sgcc_secondary":"5678","history_crcgas":True}
        config=config_from_options(self.options)
        async def sgcc(suffix):
            v=cache["h.j" if suffix=="1234" else "h.l"]
            return {k:v[k] for k in ("daily","monthly")}
        async def gas():
            return {k:cache["h.g"][k] for k in ("usage","charge")}
        self.sources=HistorySources(config,sgcc,gas,clock=lambda:NOW)
        self.runtime=IndependentRuntime(self.editor,SET,self.options,self.sources,catalog(),uc.registry(),hc.registry())
        self.reader=Reader()
        self.reader.values.update({e:v for e,v in ureader.values.items() if e not in {old.utilities.refs[k].entity_id for k in cache}})
        self.reader.values.update(home_profile(old.home.data,"normal"))
        for b in bs:
            cid=b.target.id.removeprefix("native:")
            for role in b.roles:
                e=role.entities[0].entity_id
                if cid.startswith("appliance."):
                    k=cid.split(".")[-1]
                    self.reader.values[e]=(STATES[k][role.role],ATTRS.get(k,{}).get(role.role,{}))
                elif cid.startswith("lights."):
                    self.reader.values[e]=("on",{"supported_color_modes":["color_temp"],"color_mode":"color_temp",
                                                "brightness":128,"color_temp_kelvin":3500})
        self.allowed={e.ref.entity_id for e in self.inventory.entities}
        self.cats=[json.loads(f.read_text()) for f in sorted((BASE/"catalogs").glob("*.json"))]
        self.menu=mod.Menu(self.cats,settings=SET)
        self.menu.install_scene_layout(build_layout(self.menu))

    def params(self,cap):
        return {k:PARAMS[k] for k in cap.get("parameter_slots",{})}

    async def test_all_registered_dispatch_and_hidden_boundary(self):
        counts=Counter()
        hidden=set()
        errors=[]
        session=await self.runtime.session(NOW)
        self.assertFalse(any(k.startswith("h.") for k in session.profile.utilities.refs))
        for cid,cap in self.menu.capabilities.items():
            result=await self.runtime.execute(session,cap,self.menu._query(cid,self.params(cap)),self.reader,
                Response,"zh-CN",current=lambda:True)
            if session.assessments[cid].status=="hidden":
                hidden.add(cid)
                self.assertIsNotNone(result.error,cid)
            elif result.error is not None or not result.response.speech:
                errors.append((cid,result.error))
            else:
                counts[cap["intent"]]+=1
        self.assertEqual(hidden,HIDDEN)
        self.assertEqual(errors,[])
        self.assertEqual(counts,{"LuxeLightQuery":144,"LuxeApplianceQuery":78,"LuxeUtilityQuery":136,"LuxeHomeQuery":83})
        self.assertTrue(all(e.entity_id in self.allowed for refs,_ in self.reader.calls for e in refs))
        print("V100_NO_YAML_DISPATCH="+json.dumps({"executed":sum(counts.values()),"hidden":len(hidden),"modules":counts}))

    async def test_all_visible_scenes_numeric_and_natural_actual_agent(self):
        a,conv,it,module=load_independent()
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        menu=Menu(self.cats,settings=SET)
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        menu.install_scene_layout(layout.build_layout(menu))
        it.async_get=lambda _:self.fail("legacy registration accessed")
        it.async_handle=AsyncMock(side_effect=AssertionError("legacy execution"))
        conv.async_get_agent=lambda *_:self.fail("HA recognizer or fallback accessed")
        conv.async_converse=AsyncMock(side_effect=AssertionError("fallback"))
        agent=module.IndependentAgent(NS(),"entry",menu,"fallback",self.runtime,
                                      reader_factory=lambda _:self.reader,clock=lambda:NOW)
        session=await self.runtime.session(NOW)
        visible=lambda c:session.assessments[c["id"]].status!="hidden"
        original=self.runtime.execute
        calls=[]
        async def track(session,cap,reply,*args,**kw):
            result=await original(session,cap,reply,*args,**kw)
            calls.append((cap["id"],tuple(sorted(reply.slots.items())),result.error))
            return result
        self.runtime.execute=track
        async def ask(text,cid):
            u=NS(text=text,conversation_id=cid,context=NS(user_id=None),device_id=None,satellite_id=None,
                 language="zh-CN",extra_system_prompt=None)
            response=(await agent.async_process(u)).response
            evidence=response.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
            if calls and text not in ("help","exit") and all(err is None for _,_,err in calls):
                self.assertEqual(evidence["route"],"native",text)
                self.assertEqual(sorted(c["id"] for c in evidence["capabilities"]),sorted(k for k,_,_ in calls))
                self.assertTrue(all(c["status"]=="completed" for c in evidence["capabilities"]))
            return response.speech
        errors=[];completed=0;hidden=0;alias_count=0;hidden_alias_count=0
        for sid,scene in menu.scenes.items():
            phrases=sorted(q for q,target in menu.scene_language.exact.items() if target==sid)
            self.assertTrue(phrases,sid)
            if not menu._available(sid,visible):
                hidden+=1
                for phrase in phrases:
                    await ask("exit","natural")
                    calls.clear()
                    response=await ask(phrase,"natural")
                    self.assertFalse(calls,(sid,phrase,response))
                    self.assertTrue(response.strip(),(sid,phrase))
                    hidden_alias_count+=1
                continue
            cap=menu._parameter_cap(sid)
            params=self.params(cap)
            await ask("help","numeric")
            calls.clear()
            numeric=await ask(path_for(menu,sid,"scene",visible),"numeric")
            if cap.get("parameter"):
                numeric=await ask(INPUTS[cap["parameter"]],"numeric")
            numeric_calls=tuple(calls)
            # Every registered, unambiguous scene phrase must execute the
            # same ordered capabilities and exact slots as numeric navigation.
            # Keep fresh conversation focus between alternatives.
            if sid=="scene.home.overview":
                for heading in ("👨‍👩‍👧‍👦 家庭成员（Wi-Fi）","🔒 入户门锁","🪟 开合状态","💡 灯光","🌡️ 室内环境"):
                    self.assertIn("\n\n"+heading+"\n",numeric)
                for fact in ("已连接：爸爸、奶奶","未配置：爷爷","主卧窗帘：已关闭","次卧窗帘：已关闭",
                             "客餐厅窗帘：已关闭","马桶盖：已合上"):
                    self.assertIn(fact,numeric)
                for unwanted in ("安全及异常","🔒 门锁及开合状态","🤖 家电","暂无家电运行","以上为家庭 Wi-Fi 连接状态","未监测：","燃气热水器","（2人）"):
                    self.assertNotIn(unwanted,numeric)
            self.assertTrue(numeric_calls,sid)
            self.assertTrue(all(err is None for _,_,err in numeric_calls),sid)
            self.assertTrue(set(k for k,_,_ in numeric_calls)<=set(scene.members),sid)
            for cid,slots,_ in numeric_calls:
                self.assertEqual(dict(slots),menu._query(cid,params).slots,(sid,cid))
            good=True
            for phrase in phrases:
                await ask("exit","natural")
                calls.clear()
                natural=await ask(phrase,"natural")
                if cap.get("parameter"):
                    self.assertFalse(calls,(sid,phrase))
                    self.assertIn("请输入",natural,(sid,phrase))
                    natural=await ask(INPUTS[cap["parameter"]],"natural")
                natural_calls=tuple(calls)
                alias_count+=1
                if numeric_calls!=natural_calls or numeric!=natural:
                    errors.append({"scene":sid,"numeric":numeric_calls,"natural":natural_calls,
                                   "same_reply":numeric==natural,"natural_prompt":phrase})
                    good=False
            if good:
                completed+=1
        self.assertEqual(errors,[])
        self.assertEqual(alias_count+hidden_alias_count,len(menu.scene_language.exact))
        self.assertGreater(alias_count,149)
        self.assertEqual((completed,hidden),(149,1))
        it.async_handle.assert_not_awaited()
        conv.async_converse.assert_not_awaited()
        print("V100_NO_YAML_SCENES="+json.dumps({"numeric":completed,"natural":completed,"hidden":hidden}))
        print("RC1_SCENE_ALIAS_MATRIX="+json.dumps({"visible_phrases":alias_count,"hidden_phrases":hidden_alias_count,"total":alias_count+hidden_alias_count,"exact_slots":True}))

    async def test_v111_actual_agent_active_presentation(self):
        # Real IndependentAgent + native readers + scene composer + final polish,
        # not a hand-written preformatted reply. No HA server or device writes.
        _,conv,it,module=load_independent()
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        menu=Menu(self.cats,settings=SET)
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        menu.install_scene_layout(layout.build_layout(menu))
        conv.async_converse=AsyncMock(side_effect=AssertionError("fallback"))
        agent=module.IndependentAgent(NS(),"entry",menu,"fallback",self.runtime,
                                      reader_factory=lambda _:self.reader,clock=lambda:NOW)
        groups={b.target.id.removeprefix("native:"):b for b in self.snapshot.bindings}
        def put(cid,role,value,**attrs):
            eid=groups[cid].entities_for(role)[0].entity_id
            self.reader.values[eid]=(value,attrs)
        async def ask(text,cid):
            u=NS(text=text,conversation_id=cid,context=NS(user_id=None),device_id=None,
                 satellite_id=None,language="zh-CN",extra_system_prompt=None)
            response=(await agent.async_process(u)).response
            return response.speech,response.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
        async def scene(sid,expected,*,wechat=False):
            session=await self.runtime.session(NOW)
            visible=lambda c:session.assessments[c["id"]].status!="hidden"
            await ask("help","numeric")
            raw,trace=await ask(path_for(menu,sid,"scene",visible),"numeric")
            self.assertEqual(trace["route"],"native",(sid,raw))
            self.assertEqual(raw,expected,(sid,raw))
            phrases=sorted(q for q,target in menu.scene_language.exact.items() if target==sid)
            self.assertTrue(phrases,sid)
            await ask("exit","natural")
            natural,ntrace=await ask(phrases[0],"natural")
            self.assertEqual(natural,expected,sid)
            self.assertEqual(ntrace["capabilities"],trace["capabilities"],sid)
            if wechat:
                from nexora_menu_test.transport_format import format_query_text
                cid="wechat:example:example"
                await ask("exit",cid)
                out,wtrace=await ask(phrases[0],cid)
                self.assertEqual(out,format_query_text(cid,expected),sid)
                self.assertEqual(wtrace["capabilities"],trace["capabilities"],sid)
        # Exercise both default short names and the original branded names
        # actually used in the existing household's confirmed bindings.
        # Keep failures independent so one scene cannot hide later failures.
        put("appliance.w","program","速洗/快速洗")
        put("appliance.w","phase","漂洗排水")
        put("appliance.w","hh","0")
        put("appliance.w","mm","10")
        with self.subTest(scene="scene.appliance.washer.progress"):
            await scene("scene.appliance.washer.progress","海尔洗衣机 · 当前洗衣进度\n\n运行状态：运行中\n洗涤程序：速洗\n当前阶段：漂洗排水\n剩余时间：10分钟",wechat=True)
        with self.subTest(scene="scene.appliance.washer.doors"):
            await scene("scene.appliance.washer.doors","海尔洗衣机 · 筒门及锁状态\n\n筒门：已关闭\n筒门锁：已锁定\n童锁：已关闭")
        with self.subTest(scene="scene.appliance.washer.detergents"):
            await scene("scene.appliance.washer.detergents","海尔洗衣机 · 洗涤剂余量\n\n洗涤剂：有剩余\n柔顺剂：已用完")
        with self.subTest(scene="scene.appliance.ac.all"):
            await scene("scene.appliance.ac.all","全部空调 · 已开启：2台\n\n主卧空调\n状态：已开启\n运行模式：制热\n室温：19.3℃\n设定温度：23.5℃\n风速：静音\n\n次卧空调\n状态：已开启\n运行模式：制冷\n室温：25℃\n设定温度：26℃\n风速：自动",wechat=True)
        put("appliance.s","main","off",current_temperature=26)
        with self.subTest(scene="scene.appliance.ac.all"):
            await scene("scene.appliance.ac.all","全部空调 · 已开启：1台\n\n主卧空调\n状态：已开启\n运行模式：制热\n室温：19.3℃\n设定温度：23.5℃\n风速：静音\n\n次卧空调\n状态：已关闭\n最近上报室温：26℃")
        with self.subTest(scene="scene.appliance.airer"):
            await scene("scene.appliance.airer","米家晾衣机\n\n正在下降\n位置：45%\n照明：已关闭")
        with self.subTest(scene="scene.appliance.fan"):
            await scene("scene.appliance.fan","餐厅风扇\n\n风扇：已开启\n风速：74%\n运行模式：自然风\n照明：已开启\n自然风场景：森林")
        with self.subTest(scene="scene.appliance.bath.sterilization"):
            await scene("scene.appliance.bath.sterilization","浴霸杀菌状态\n\n状态：杀菌中\n剩余时间：3分钟")
        with self.subTest(scene="scene.appliance.purifier.overview"):
            await scene("scene.appliance.purifier.overview","米家净水器：净水中\n假期模式：已关闭\n出水模式：默认")
        put("appliance.w","message","柔顺剂用完")
        with self.subTest(scene="washer_fault_menu_and_aliases"):
            sid="scene.appliance.washer.fault"
            expected="海尔洗衣机 · 故障及提醒\n\n柔顺剂已用完"
            await scene(sid,expected,wechat=True)
            for phrase in ("洗衣机故障状态","洗衣机故障及提醒","家电 · 洗衣机 · 故障状态"):
                await ask("exit","natural")
                out,trace=await ask(phrase,"natural")
                self.assertEqual(out,expected,phrase)
                self.assertEqual(trace["route"],"native")
                self.assertEqual([c["id"] for c in trace["capabilities"]],["appliance.washer.fault"])
        names={"appliance.w":"海尔洗衣机","appliance.a":"米家晾衣机","appliance.b":"米家浴霸","appliance.p":"米家净水器"}
        self.editor.storage.snapshot=BindingSnapshot(2,tuple(replace(b,name=names[b.target.id.removeprefix("native:")])
            if b.target.id.removeprefix("native:") in names else b for b in self.snapshot.bindings))
        with self.subTest(scene="branded_washer"):
            await scene("scene.appliance.washer.progress","海尔洗衣机 · 当前洗衣进度\n\n运行状态：运行中\n洗涤程序：速洗\n当前阶段：漂洗排水\n剩余时间：10分钟",wechat=True)
        conv.async_converse.assert_not_awaited()

    async def test_empty_bindings_no_reads_and_configured_history_only(self):
        self.editor.storage.snapshot=BindingSnapshot(2,())
        session=await self.runtime.session(NOW)
        for cid,cap in self.menu.capabilities.items():
            slots=cap["slots"]
            direct=cap["intent"]=="LuxeUtilityQuery" and (
                slots["utility_kind"] in ("e","g") and slots["utility_metric"].startswith("h_")
                or slots["utility_kind"]=="e" and slots["utility_metric"] in ("latest_usage","latest_cost"))
            self.assertEqual(session.assessments[cid].status!="hidden",direct,cid)
        self.assertFalse(self.reader.calls)

    async def test_entry_setup_unload_without_local_config_files(self):
        a,conv,it,module=load_independent()
        # Exercise real entry setup code, substituting only the external HA
        # boundary and existing editor/reader. Local config.path must never run.
        name="nexora_menu_test.entry_acceptance"
        spec=importlib.util.spec_from_file_location(name,BASE/"__init__.py")
        integration=importlib.util.module_from_spec(spec)
        # Load __init__.py as a test module within the synthetic package,
        # not as a second nested package with different relative imports.
        integration.__package__="nexora_menu_test"
        ha=ModuleType("homeassistant")
        components=ModuleType("homeassistant.components")
        components.conversation=conv
        exceptions=ModuleType("homeassistant.exceptions")
        exceptions.ConfigEntryNotReady=type("ConfigEntryNotReady",(Exception,),{})
        exceptions.ConfigEntryError=type("ConfigEntryError",(Exception,),{})
        actual_editor=__import__("nexora_menu_test.discovery.provider_editor",fromlist=["get_editor"])
        installed={}
        conv.async_set_agent=lambda hass,entry,agent:installed.update({entry.entry_id:agent})
        conv.async_get_agent=lambda hass,eid:installed.get(eid)
        conv.async_unset_agent=lambda hass,entry:installed.pop(entry.entry_id,None)
        async def job(fn,*args):
            return fn(*args)
        hass=NS(config=NS(path=lambda *_:self.fail("local YAML path requested"),time_zone="UTC"),
                async_add_executor_job=job)
        updates=[]
        entry=NS(entry_id="entry",data={**SET,"fallback_agent":"fallback","independent_native_default":True},
                 options={"native_lights":True,"native_home":False,"history_crcgas":True,"other":"keep"},
                 async_on_unload=lambda cb:None,add_update_listener=lambda cb:cb)
        def update_entry(entry,*,options):
            updates.append(options)
            entry.options=options
        hass.config_entries=NS(async_update_entry=update_entry)
        with patch.dict(sys.modules,{"homeassistant":ha,"homeassistant.components":components,
            "homeassistant.exceptions":exceptions,"nexora_menu_test.agent":a,
            "nexora_menu_test.independent_agent":module,name:integration}):
            spec.loader.exec_module(integration)
            for data,options in (({},{}),({"independent_native_default":True},{"independent_native":False}),
                                  ({},{"independent_native":1})):
                old=NS(entry_id="old",data=data,options=options)
                with patch.object(actual_editor,"get_editor",side_effect=AssertionError("legacy storage accessed")):
                    with self.assertRaisesRegex(exceptions.ConfigEntryError,"Invalid Nexora account or fallback settings"):
                        await integration.async_setup_entry(hass,old)
                self.assertFalse(installed)
                self.assertEqual(updates,[])
            with patch.object(actual_editor,"get_editor",return_value=self.editor),patch.object(IndependentRuntime,"from_hass",return_value=self.runtime):
                self.assertTrue(await integration.async_setup_entry(hass,entry))
                agent=installed["entry"]
                self.assertEqual(len(agent.menu.capabilities),443)
                self.assertEqual(updates,[])
                self.assertEqual(entry.options,{"native_lights":True,"native_home":False,"history_crcgas":True,"other":"keep"})
                self.assertIsInstance(agent,a.ConversationRouter)
                self.assertNotIn("nexora_menu_test.legacy_agent",sys.modules)
                self.assertNotIn("template_schema_verified",agent.capability_snapshot())
                for name in ("resolver","_resolve_lock","native_lights","native_appliances","native_utilities","native_home"):
                    self.assertFalse(hasattr(agent,name),name)
                self.assertTrue(await integration.async_unload_entry(hass,entry))
                self.assertTrue(agent.runtime.closed)
                self.assertFalse(agent._requests)
                self.assertFalse(agent.menu.followups.generations)
                self.runtime.closed=False
                fresh=NS(entry_id="fresh",data={**SET,"fallback_agent":"fallback"},options={},
                    async_on_unload=lambda cb:None,add_update_listener=lambda cb:cb)
                self.assertTrue(await integration.async_setup_entry(hass,fresh))
                self.assertEqual(len(installed["fresh"].menu.capabilities),443)
                self.assertEqual(updates,[])
                self.assertTrue(await integration.async_unload_entry(hass,fresh))
        self.assertTrue(self.runtime.closed)
        self.assertFalse(installed)

    async def test_alpha7_terse_dates_dispatch_exact_registered_history(self):
        a,conv,it,module=load_independent()
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        menu=Menu(self.cats,settings=SET)
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        menu.install_scene_layout(layout.build_layout(menu))
        it.async_handle=AsyncMock(side_effect=AssertionError("legacy execution"))
        conv.async_get_agent=lambda *_:self.fail("HA recognizer or fallback accessed")
        conv.async_converse=AsyncMock(side_effect=AssertionError("fallback"))
        agent=module.IndependentAgent(NS(),"entry",menu,"fallback",self.runtime,
                                      reader_factory=lambda _:self.reader,clock=lambda:NOW)
        calls=[]
        original=self.runtime.execute
        async def track(session,cap,reply,*args,**kw):
            result=await original(session,cap,reply,*args,**kw)
            calls.append((cap["id"],{k:reply.slots[v] for k,v in cap.get("parameter_slots",{}).items()},result.error))
            return result
        self.runtime.execute=track
        cases=[
            ("主账户2026年11月电费","utility.electric.j.history.h_month_cost.h_month_cost_explicit",{"year":2026,"month":11},"12.34"),
            ("第二账户2026年11月电费","utility.electric.l.history.h_month_cost.h_month_cost_explicit",{"year":2026,"month":11},"12.34"),
            ("2026年11月燃气费","utility.gas.history.h_month_cost.h_month_cost_explicit",{"year":2026,"month":11},"12.34"),
            ("2026年11月水费","utility.water.history.history_cost.history_cost_year",{"month":11},"12.34"),
            ("2025年1月水费","utility.water.history.history_cost.history_cost_last_year",{"month":1},"32.00"),
        ]
        for i,(q,cid,params,value) in enumerate(cases):
            with self.subTest(q=q):
                calls.clear()
                u=NS(text=q,conversation_id=f"alpha7-date-{i}",context=NS(user_id=None),
                     device_id=None,satellite_id=None,language="zh-CN",extra_system_prompt=None)
                result=await agent.async_process(u)
                self.assertEqual(calls,[(cid,params,None)])
                self.assertIn(value,result.response.speech)
        calls.clear()
        u=NS(text="查询2026年2月30日用电量",conversation_id="alpha7-invalid",
             context=NS(user_id=None),device_id=None,satellite_id=None,
             language="zh-CN",extra_system_prompt=None)
        result=await agent.async_process(u)
        self.assertIn("日期无效",result.response.speech)
        self.assertNotIn("未来",result.response.speech)
        self.assertFalse(calls)
        for q in ("2027年1月燃气费","2027年1月水费"):
            u=NS(text=q,conversation_id="alpha8-future:"+q,context=NS(user_id=None),
                 device_id=None,satellite_id=None,language="zh-CN",extra_system_prompt=None)
            result=await agent.async_process(u)
            self.assertIn("未来日期",result.response.speech)
            self.assertFalse(calls)
        conv.async_converse.assert_not_awaited()
        it.async_handle.assert_not_awaited()

    async def test_beta_empty_store_runtime_does_not_bind_candidates_or_read_sources(self):
        from test_v100_binding_storage import Backend
        from test_v100_provider_roles import inventory
        from test_v100_discovery_scanner import ent
        from nexora_menu_test.discovery.provider_editor import ProviderEditor
        from nexora_menu_test.discovery.storage import BindingStorage
        backend=Backend()
        inv=inventory(ent("light.candidate",name="客厅吸顶灯",area_id="living"))
        async def discover(i):
            return roles.discover_provider_roles(i)
        editor=ProviderEditor(BindingStorage(backend),lambda:inv,discover)
        config=config_from_options({})
        async def denied(*args):
            self.fail("Unconfigured historical source read")
        runtime=IndependentRuntime(editor,SET,{},HistorySources(config,denied,denied,clock=lambda:NOW),
                                   catalog(),uc.registry(),hc.registry())
        session=await runtime.session(NOW)
        self.assertEqual(editor.storage.snapshot,BindingSnapshot(0))
        self.assertEqual(backend.writes,0)
        self.assertTrue(all(a.status=="hidden" for cid,a in session.assessments.items() if cid.startswith("lights.")))
        self.assertFalse(session.profile.groups)
        self.assertFalse(session.profile.utilities.refs)
        view=await editor.async_open()
        self.assertTrue(view.preview.proposals)
        self.assertEqual(backend.writes,0)
        await editor.async_confirm_discovery(view)
        updated=await runtime.session(NOW)
        self.assertEqual(backend.writes,1)
        self.assertIn("lights.living_ceiling",updated.profile.groups)
        self.assertTrue(any(a.status!="hidden" for cid,a in updated.assessments.items() if cid.startswith("lights.")))

    async def test_rc3_overview_distinguishes_activity_from_powered_on(self):
        session=await self.runtime.session(NOW)
        d=session.profile.home.data
        # The overview shows paused activity, not idle or merely powered-on
        # devices. The independent powered-on query still retains its scope.
        self.reader.values.update(home_profile(d,"normal"))
        a=d["app"]
        self.reader.values.update({
            a["m"]["main"]:("cool",{"hvac_action":"idle"}),
            a["w"]["power"]:("on",{}),
            a["w"]["phase"]:("洗涤",{}),
            a["w"]["cycle"]:("on",{}),
            a["w"]["mode"]:("暂停",{}),
            a["w"]["message"]:("无",{}),
            d["heater"]:("on",{}),
        })
        _,conv,it,module=load_independent()
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        menu=Menu(self.cats,settings=SET)
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        menu.install_scene_layout(layout.build_layout(menu))
        conv.async_converse=AsyncMock(side_effect=AssertionError("overview delegated"))
        agent=module.IndependentAgent(NS(),"entry",menu,"fallback",self.runtime,
                                      reader_factory=lambda _:self.reader,clock=lambda:NOW)
        async def ask(text,cid):
            u=NS(text=text,conversation_id=cid,context=NS(user_id=None),device_id=None,
                 satellite_id=None,language="zh-CN",extra_system_prompt=None)
            response=(await agent.async_process(u)).response
            return response.speech,response.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
        visible=lambda c:session.assessments[c["id"]].status!="hidden"
        await ask("help","numeric")
        numeric,evidence=await ask(path_for(menu,"scene.home.overview","scene",visible),"numeric")
        self.assertEqual(evidence["route"],"native")
        self.assertEqual([c["id"] for c in evidence["capabilities"]],
                         ["home.overview.overview_all","home.overview.apps_on_all"])
        self.assertEqual(numeric.count("全屋概况"),1)
        self.assertIn("洗衣机：已暂停（洗涤）",numeric)
        self.assertNotIn("主卧空调",numeric)
        self.assertNotIn("燃气热水器",numeric)
        self.assertNotIn("安全及异常",numeric)
        self.assertNotIn("暂未确认到异常",numeric)
        self.assertLess(numeric.index("洗衣机：已暂停"),numeric.index("室内环境"))
        for phrase in ("全屋概况","家里现在什么情况"):
            natural,trace=await ask(phrase,phrase)
            self.assertEqual(natural,numeric)
            self.assertEqual(trace["capabilities"],evidence["capabilities"])
        direct,trace=await ask("家里有哪些电器开着","precise")
        self.assertEqual(trace["capabilities"],[{"id":"home.overview.apps_on_all","status":"completed"}])
        self.assertIn("燃气热水器已开启（不代表燃烧中）",direct)
        conv.async_converse.assert_not_awaited()

    async def test_rc4_actual_agent_member_routes_share_recorder_backend(self):
        from nexora_menu_test.providers.home.presence_backend import PresenceBackend
        from nexora_menu_test.providers.home.presence_sources import Sources
        from nexora_menu_test.providers.home.presence_history import GAP
        session=await self.runtime.session(NOW)
        data=session.profile.home.data
        parent=session.profile.home.refs
        ids={n:rows[0] for n,rows in data["family"].items() if rows}
        self.reader.values[ids["妈妈"]]=(GAP,{})
        def sources(refs,known=()):
            if not refs:
                return Sources()
            return Sources(tuple(refs),tuple(refs),
                           tuple(self.reader.values[r.entity_id][0] for r in refs),
                           False,True)
        self.reader.family_sources=sources
        t=NOW.timestamp()
        history={}
        for n,eid in ids.items():
            history[eid]=((t-7200,"not_home"),(t-3600,"home")) if n!="妈妈" else (
                (t-10800,"home"),(t-7200,"not_home"),(t-100,GAP))
        queries=[]
        async def job(selected,start,end):
            queries.append(selected)
            return {eid:history[eid] for eid in selected}
        backend=PresenceBackend(job)
        self.runtime.presence_backend=backend
        a,conv,it,module=load_independent()
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        menu=Menu(self.cats,settings=SET)
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        menu.install_scene_layout(layout.build_layout(menu))
        conv.async_converse=AsyncMock(side_effect=AssertionError("family delegated"))
        agent=module.IndependentAgent(NS(),"entry",menu,"fallback",self.runtime,
                                      reader_factory=lambda _:self.reader,clock=lambda:NOW)
        async def ask(text,cid):
            u=NS(text=text,conversation_id=cid,context=NS(user_id=None),device_id=None,satellite_id=None,
                 language="zh-CN",extra_system_prompt=None)
            response=(await agent.async_process(u)).response
            evidence=response.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
            return response.speech,evidence
        expected="爸爸：已连接（今日 16:00）\n妈妈：未连接（今日 15:00）\n爷爷：未配置\n奶奶：已连接（今日 16:00）"
        visible=lambda c:session.assessments[c["id"]].status!="hidden"
        for sid,caps in (("scene.home.overview",["home.overview.overview_all","home.overview.apps_on_all"]),
                         ("scene.home.family",["home.family.family_all"])):
            cid="numeric:"+sid
            await ask("help",cid)
            numeric,trace=await ask(path_for(menu,sid,"scene",visible),cid)
            self.assertEqual(trace["route"],"native")
            self.assertEqual([c["id"] for c in trace["capabilities"]],caps)
            self.assertIn(expected,numeric)
            self.assertNotIn("部分状态来自历史记录",numeric)
            phrase=next(q for q,target in sorted(menu.scene_language.exact.items()) if target==sid)
            natural,other=await ask(phrase,"natural:"+sid)
            self.assertEqual(natural,numeric)
            self.assertEqual(other["capabilities"],trace["capabilities"])
        one,trace=await ask("妈妈在家吗","single")
        self.assertEqual(trace["route"],"native")
        self.assertIn("妈妈：未连接家庭 Wi-Fi（今日 15:00）",one)
        self.assertNotIn("部分状态来自历史记录",one)
        cap=self.menu.capabilities["home.family.family_count_all"]
        count=await self.runtime.execute(session,cap,self.menu._query(cap["id"],{}),
            self.reader,Response,"zh-CN",current=lambda:True)
        self.assertIsNone(count.error)
        self.assertIn("已连接：2人",count.response.speech)
        self.assertIn("未连接：1人",count.response.speech)
        self.assertNotIn("部分状态来自历史记录",count.response.speech)
        self.assertEqual(len(queries),6)
        self.assertTrue(all(set(q)==set(ids.values()) for q in queries))
        await agent.async_close()
        self.assertTrue(backend._closed)
        self.assertFalse(backend._entries)
        conv.async_converse.assert_not_awaited()

    async def test_rc1_partial_scene_actual_agent_retains_valid_unknown_and_missing_facts(self):
        from nexora_menu_test.reply_format import COVERAGE_NOTE
        from nexora_menu_test.executor import ExecutionResult
        selected={
            "lights.living_ceiling","lights.living_spot","lights.living_strip","lights.dining_fan",
            "home.environment.主卧","home.environment.次卧","home.presence.玄关",
            "home.family.爸爸","home.family.妈妈","home.battery.门锁主电池",
            "home.water.厨房","home.curtain.主卧","home.lock","appliance.w","appliance.p",
        }
        # Keep the real registry inventory, but intentionally bind only a
        # subset of it. Unbound registry entities must never be queried.
        bs=[]
        for b in self.snapshot.bindings:
            cid=b.target.id.removeprefix("native:")
            if cid not in selected:
                continue
            if cid=="home.environment.主卧":
                b=replace(b,roles=tuple(r for r in b.roles if r.role=="temp"))
            bs.append(b)
        self.assertEqual({b.target.id.removeprefix("native:") for b in bs},selected)
        self.editor.storage.snapshot=BindingSnapshot(2,tuple(bs))
        allowed={e.entity_id for b in bs for role in b.roles for e in role.entities}
        session=await self.runtime.session(NOW)
        d=session.profile.home.data
        groups={b.target.id.removeprefix("native:"):b for b in bs}
        def put(cid,role,value,**attrs):
            eid=groups[cid].entities_for(role)[0].entity_id
            self.reader.values[eid]=(value,attrs)
        for cid,value in (
            ("lights.living_ceiling","on"),("lights.living_spot","off"),
            ("lights.living_strip","unavailable"),("lights.dining_fan","unknown"),
        ):
            put(cid,"light",value,supported_color_modes=["color_temp"])
        put("home.environment.主卧","temp","0")
        put("home.environment.次卧","temp","unavailable")
        put("home.environment.次卧","hum","55")
        put("home.presence.玄关","presence","有人")
        put("home.presence.玄关","lux","0")
        put("home.presence.玄关","present","0")
        put("home.family.爸爸","tracker","home")
        put("home.family.妈妈","tracker","unknown")
        put("home.battery.门锁主电池","battery","0")
        put("home.water.厨房","moisture","是")
        put("home.curtain.主卧","cover","closed",current_position=0)
        put("home.lock","lock","unknown")
        put("appliance.w","power","off")
        put("appliance.p","ppc","0")
        put("appliance.p","ro","unknown")
        _,conv,it,module=load_independent()
        Menu=__import__("nexora_adapter_test.menu",fromlist=["Menu"]).Menu
        menu=Menu(self.cats,settings=SET)
        layout=__import__("nexora_adapter_test.scene_layout",fromlist=["build_layout"])
        menu.install_scene_layout(layout.build_layout(menu))
        conv.async_converse=AsyncMock(side_effect=AssertionError("partial query delegated"))
        agent=module.IndependentAgent(NS(),"entry",menu,"fallback",self.runtime,
                                     reader_factory=lambda _:self.reader,clock=lambda:NOW)
        visible=lambda c:session.assessments[c["id"]].status!="hidden"
        async def ask(text,cid):
            u=NS(text=text,conversation_id=cid,context=NS(user_id=None),device_id=None,
                 satellite_id=None,language="zh-CN",extra_system_prompt=None)
            response=(await agent.async_process(u)).response
            return response.speech,response.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
        async def scene(sid,expected_route="native"):
            await ask("help","numeric")
            out,trace=await ask(path_for(menu,sid,"scene",visible),"numeric")
            self.assertEqual(trace["route"],expected_route,(sid,out))
            phrases=sorted(q for q,target in menu.scene_language.exact.items() if target==sid)
            self.assertTrue(phrases,sid)
            await ask("exit","natural")
            natural,ntrace=await ask(phrases[0],"natural")
            self.assertEqual(natural,out,sid)
            self.assertEqual(ntrace["route"],expected_route,sid)
            self.assertEqual(ntrace["capabilities"],trace["capabilities"],sid)
            return out,trace
        self.reader.calls.clear()
        cases=(
            ("scene.lights.all",("灯具总数：4组","已开启1组：客厅吸顶灯","不可用1组：客厅灯带","状态未知1组：餐厅风扇灯",COVERAGE_NOTE)),
            ("scene.home.env.whole",("主卧温度：0℃","主卧湿度：数据不可用","次卧温度：数据不可用","次卧湿度：55%","客餐厅","平均温度：0℃",COVERAGE_NOTE)),
            ("scene.home.presence.entry",("人体感应：有人","0 lx","已持续：0分钟")),
            ("scene.home.family",("已连接（1人）：爸爸","状态未知（1人）：妈妈","未配置（2人）：爷爷、奶奶","以上为家庭 Wi-Fi 连接状态")),
            ("scene.home.battery.all",("门锁主电池：0%","门锁猫眼电池：数据不可用",COVERAGE_NOTE)),
            ("scene.home.safety.water_all_all",("厨房：检测到浸水","阳台：状态无法确认",COVERAGE_NOTE)),
            ("scene.home.access.curtains",("主卧窗帘：已关闭",)),
            ("scene.appliance.washer.progress",("已关机",)),
            ("scene.appliance.purifier.filter_health",("PPC滤芯剩余0%","RO滤芯剩余数据不可用","建议更换","寿命数据不可用")),
        )
        for sid,facts in cases:
            with self.subTest(scene=sid):
                out,trace=await scene(sid)
                for fact in facts:
                    self.assertIn(fact,out,(sid,out))
                self.assertTrue(all(c["status"]=="completed" for c in trace["capabilities"]),trace)
                if sid=="scene.appliance.washer.progress":
                    self.assertEqual({c["id"] for c in trace["capabilities"] if c["status"]=="completed"},
                                     {"appliance.washer.status","appliance.washer.power"})
        # v1.1.0: the aggregate remains a status query with one bound device.
        # Exact replies on both routes must keep meaningful data, but omit
        # redundant endpoints and generic position-source wording.
        out,trace=await scene("scene.home.access.curtains")
        self.assertEqual(out,"全屋窗帘状态\n\n主卧窗帘：已关闭")
        for raw,position,expected,explicit in (
            ("closed",0,"已关闭","已关闭（0%）"),
            ("open",100,"已打开","已打开（100%）"),
            ("open",65,"已打开（65%）","已打开（65%）"),
            ("opening",35,"正在打开（35%）","正在打开（35%）"),
            ("open",0,"已打开（位置0%，状态与位置不一致）","已打开（位置0%，状态与位置不一致）"),
        ):
            put("home.curtain.主卧","cover",raw,current_position=position)
            await ask("exit","curtain-check")
            for query,label,capability in (
                ("主卧窗帘状态",expected,"curtain_master"),
                ("主卧窗帘开合百分比",explicit,"curtain_pos_master"),
            ):
                text,trace=await ask(query,"curtain-check")
                self.assertEqual(text,"主卧窗帘："+label,(query,text))
                self.assertEqual(trace["route"],"native")
                self.assertEqual(trace["capabilities"],[{"id":"home.access.curtains."+capability,"status":"completed"}])
        put("home.curtain.主卧","cover","closed",current_position=0)
        # Inject a failure at a single registered execution boundary,
        # not in the formatter. Preserve the successful sibling reply.
        original=self.runtime.execute
        async def fail_one(session,cap,reply,*args,**kwargs):
            if cap["id"]=="home.env.temp_max_all":
                return ExecutionResult(error="模拟温度统计失败")
            return await original(session,cap,reply,*args,**kwargs)
        self.runtime.execute=fail_one
        try:
            out,trace=await scene("scene.home.env.whole",expected_route="native_error")
            self.assertIn("模拟温度统计失败",out)
            self.assertIn("主卧温度：0℃",out)
            self.assertIn("次卧湿度：55%",out)
            self.assertEqual(trace["route"],"native_error")
            failed=[c for c in trace["capabilities"] if c["status"]!="completed"]
            self.assertEqual([c["id"] for c in failed],["home.env.temp_max_all"],trace)
            self.assertEqual({c["id"] for c in trace["capabilities"] if c["status"]=="completed"},
                             {"home.env.env_all","home.env.temp_min_all","home.env.hum_max_all","home.env.hum_min_all"},trace)
        finally:
            self.runtime.execute=original
        self.assertTrue(all(e.entity_id in allowed for refs,_ in self.reader.calls for e in refs))
        self.assertEqual(self.editor.storage.snapshot,BindingSnapshot(2,tuple(bs)))
        conv.async_converse.assert_not_awaited()
        print("RC1_PARTIAL_SCENE_MATRIX="+json.dumps({"scenes":len(cases),"injected_failure":1,
                                                    "bound_groups":len(bs),"numeric_natural_parity":True}))

    async def test_rc1_fresh_and_beta2_entry_setup_preserve_exact_storage_and_history_options(self):
        from copy import deepcopy
        from test_v100_binding_storage import Backend
        from nexora_menu_test.core.bindings import BindingDisposition
        from nexora_menu_test.discovery.storage import BindingStorage,encode
        from nexora_menu_test.discovery import storage,scanner
        from nexora_menu_test.providers.utilities import history_sources
        # A Beta.2-shaped schema-1 snapshot: all 83 groups, one explicit
        # exclusion, 82 active decisions, confirmed identity and custom name.
        excluded=group("home.family.爷爷",{},disposition=BindingDisposition.EXCLUDED)
        bs=tuple(replace(b,name="测试灯具") if b.target.id=="native:lights.living_ceiling" else b
                 for b in self.snapshot.bindings)+(excluded,)
        saved=BindingSnapshot(17,bs)
        self.assertEqual(len(saved.bindings),83)
        raw=encode(saved)
        from nexora_menu_test.discovery.openings import plan_opening_migration,is_opening_binding
        migrated=plan_opening_migration(saved)
        self.assertEqual(migrated.revision,18)
        self.assertEqual(len(migrated.bindings),83)
        self.assertEqual(sum(is_opening_binding(b) for b in migrated.bindings),4)
        self.assertEqual(tuple(b for b in migrated.bindings if not is_opening_binding(b)),
                         tuple(b for b in saved.bindings if not b.target.id.startswith("native:home.curtain.") and b.target.id!="native:home.lid"))
        backends={"beta2":Backend(deepcopy(raw)),"fresh":Backend(),"invalid":Backend()}
        for backend in backends.values():
            backend.async_load=AsyncMock(wraps=backend.async_load)
        a,conv,it,module=load_independent()
        name="nexora_menu_test.rc1_entry_lifecycle"
        spec=importlib.util.spec_from_file_location(name,BASE/"__init__.py")
        integration=importlib.util.module_from_spec(spec)
        integration.__package__="nexora_menu_test"
        ha=ModuleType("homeassistant")
        components=ModuleType("homeassistant.components")
        components.conversation=conv
        exceptions=ModuleType("homeassistant.exceptions")
        exceptions.ConfigEntryNotReady=type("ConfigEntryNotReady",(Exception,),{})
        exceptions.ConfigEntryError=type("ConfigEntryError",(Exception,),{})
        installed={}
        listeners=[]
        conv.async_set_agent=lambda hass,entry,agent:installed.update({entry.entry_id:agent})
        conv.async_get_agent=lambda hass,eid:installed.get(eid)
        conv.async_unset_agent=lambda hass,entry:installed.pop(entry.entry_id,None)
        conv.async_converse=AsyncMock(side_effect=AssertionError("unexpected fallback"))
        async def job(fn,*args):
            return fn(*args)
        hass=NS(data={},config=NS(path=lambda *_:self.fail("legacy YAML path accessed"),
                                   config_dir="/synthetic-config",time_zone="UTC"),
                async_add_executor_job=job,
                config_entries=NS(async_update_entry=lambda *a,**kw:self.fail("setup rewrote entry")))
        def entry(eid,data,options):
            return NS(entry_id=eid,domain="nexora",data=data,options=options,
                      async_on_unload=lambda cb:None,
                      add_update_listener=lambda cb:listeners.append((eid,cb)) or (lambda:None))
        base={**SET,"fallback_agent":"fallback"}
        legacy_options={**self.options,"native_lights":True,"native_home":False,
                        "independent_native":True,"other":"keep"}
        beta=entry("beta2",{**base,"independent_native_default":True},legacy_options)
        fresh=entry("fresh",dict(base),{})
        invalid=entry("invalid",dict(base),{"history_sgcc_primary":"1234","history_sgcc_secondary":"001234"})
        original={e.entry_id:(deepcopy(e.data),deepcopy(e.options)) for e in (beta,fresh,invalid)}
        entries={e.entry_id:e for e in (beta,fresh,invalid)}
        hass.config_entries.async_get_entry=entries.get
        source_reads=[]
        def read_sgcc(config_dir,suffix):
            source_reads.append((config_dir,suffix))
            return {"daily":[],"monthly":[{"period":"2026-11","usage":21,"charge":12.34}]}
        with patch.dict(sys.modules,{"homeassistant":ha,"homeassistant.components":components,
            "homeassistant.exceptions":exceptions,"nexora_menu_test.agent":a,
            "nexora_menu_test.independent_agent":module,name:integration}), \
             patch.object(storage,"create_storage",side_effect=lambda hass,eid:BindingStorage(backends[eid])), \
             patch.object(scanner,"async_scan",return_value=self.inventory), \
             patch.object(history_sources,"read_sgcc",side_effect=read_sgcc):
            spec.loader.exec_module(integration)
            with self.assertRaises(exceptions.ConfigEntryNotReady):
                await integration.async_setup_entry(hass,invalid)
            self.assertFalse(installed)
            self.assertFalse(listeners)
            for e in (fresh,beta):
                self.assertTrue(await integration.async_setup_entry(hass,e))
                backend=backends[e.entry_id]
                backend.async_load.assert_not_awaited()
                self.assertEqual(backend.writes,0)
                self.assertFalse(source_reads)
                agent=installed[e.entry_id]
                self.assertEqual(len(agent.menu.capabilities),443)
                self.assertEqual(len(agent.menu.scenes),150)
                agent.clock=lambda:NOW
                agent.reader_factory=lambda _:self.reader
                session=await agent.runtime.session(NOW)
                if e is fresh:
                    self.assertEqual(agent.runtime.editor.storage.snapshot,BindingSnapshot(0))
                    self.assertTrue(all(a.status=="hidden" for a in session.assessments.values()))
                    self.assertFalse(agent.runtime.config.electricity)
                    self.assertFalse(agent.runtime.config.gas)
                else:
                    self.assertEqual(agent.runtime.editor.storage.snapshot,migrated)
                    self.assertEqual(agent.runtime.config,config_from_options(self.options))
                    self.assertEqual(session.assessments["home.family.person_grandfather"].status,"hidden")
                    self.assertEqual(session.assessments["lights.fixtures.living_ceiling.single_state"].status,"visible")
                    for q,suffix,cid in (
                        ("主账户2026年11月电费","1234","utility.electric.j.history.h_month_cost.h_month_cost_explicit"),
                        ("第二账户2026年11月电费","5678","utility.electric.l.history.h_month_cost.h_month_cost_explicit"),
                    ):
                        u=NS(text=q,conversation_id=q,context=NS(user_id=None),device_id=None,
                             satellite_id=None,language="zh-CN",extra_system_prompt=None)
                        response=(await agent.async_process(u)).response
                        evidence=response.as_dict()["speech"]["plain"]["extra_data"]["nexora_execution"]
                        self.assertEqual(evidence["route"],"native",response.speech)
                        self.assertEqual(evidence["capabilities"],[{"id":cid,"status":"completed"}])
                        self.assertIn("12.34",response.speech)
                        self.assertEqual(source_reads[-1],("/synthetic-config",suffix))
                    self.assertEqual(len(source_reads),2)
                old_editor=agent.runtime.editor
                old_view=await old_editor.async_open()
                self.assertTrue(await integration.async_unload_entry(hass,e))
                self.assertTrue(agent.runtime.closed)
                self.assertNotIn(e.entry_id,installed)
                self.assertNotIn(e.entry_id,hass.data["nexora_provider_editors"])
                self.assertTrue(old_editor._closed)
                self.assertIsNone(old_editor._profiles)
                if e is beta:
                    # Re-enable the same entry after temporary unload.
                    self.assertTrue(await integration.async_setup_entry(hass,e))
                    enabled=installed[e.entry_id]
                    self.assertIsNot(enabled,agent)
                    self.assertIsNot(enabled.runtime.editor,old_editor)
                    self.assertFalse(enabled.performance_snapshot()["stages"])
                    self.assertFalse(enabled.menu.sessions)
                    self.assertEqual((await enabled.runtime.editor.async_open()).snapshot,migrated)
                    with self.assertRaises(ValueError):
                        await enabled.runtime.editor.async_clear(old_view,"lights.living_ceiling")
                    # Exercise the registered configuration-update listener
                    # using HA reload boundary doubles and real unload/setup.
                    async def reload(eid):
                        self.assertEqual(eid,e.entry_id)
                        await integration.async_unload_entry(hass,e)
                        return await integration.async_setup_entry(hass,e)
                    hass.config_entries.async_reload=AsyncMock(side_effect=reload)
                    await listeners[-1][1](hass,e)
                    hass.config_entries.async_reload.assert_awaited_once_with(e.entry_id)
                    reloaded=installed[e.entry_id]
                    self.assertTrue(enabled.runtime.closed)
                    self.assertIsNot(reloaded.runtime.editor,enabled.runtime.editor)
                    self.assertEqual((await reloaded.runtime.editor.async_open()).snapshot,migrated)
                    self.assertFalse(reloaded.performance_snapshot()["stages"])
                    await integration.async_unload_entry(hass,e)
            self.assertFalse(hass.data["nexora_provider_editors"])
            self.assertFalse(installed)
        self.assertEqual([eid for eid,_ in listeners],["fresh","beta2","beta2","beta2"])
        self.assertEqual(backends["beta2"].data,encode(migrated))
        self.assertIsNone(backends["fresh"].data)
        self.assertIsNone(backends["invalid"].data)
        self.assertEqual({k:b.writes for k,b in backends.items()},{"beta2":1,"fresh":0,"invalid":0})
        backends["invalid"].async_load.assert_not_awaited()
        for e in (beta,fresh,invalid):
            self.assertEqual((e.data,e.options),original[e.entry_id])
        conv.async_converse.assert_not_awaited()
        print("RC1_ENTRY_SETUP_MATRIX=fresh, Beta.2-shaped 83 groups, invalid source options; one migration, zero other writes")

    async def test_rc1_permanent_remove_only_own_store_and_readd_is_empty(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from nexora_menu_test.discovery.storage import encode
        from nexora_menu_test.discovery import provider_editor,scanner,storage
        from nexora_menu_test.core.bindings import BindingDisposition
        a,conv,it,module=load_independent()
        name="nexora_menu_test.rc1_remove_entry"
        spec=importlib.util.spec_from_file_location(name,BASE/"__init__.py")
        integration=importlib.util.module_from_spec(spec)
        integration.__package__="nexora_menu_test"
        ha=ModuleType("homeassistant")
        components=ModuleType("homeassistant.components")
        components.conversation=conv
        exceptions=ModuleType("homeassistant.exceptions")
        exceptions.ConfigEntryError=type("ConfigEntryError",(Exception,),{})
        exceptions.ConfigEntryNotReady=type("ConfigEntryNotReady",(Exception,),{})
        core=ModuleType("homeassistant.core")
        core.CoreState=NS(starting="starting",running="running")
        helpers=ModuleType("homeassistant.helpers")
        store_module=ModuleType("homeassistant.helpers.storage")
        removed=[]
        saved=BindingSnapshot(4,(group("lights.living_ceiling",{"light":["light.test"]}),
                                 group("home.family.爷爷",{},disposition=BindingDisposition.EXCLUDED)))
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            directory=root/".storage"
            directory.mkdir()
            (root/"sgcc").mkdir()
            protected={root/"sgcc"/"sgcc_usage.db":b"SGCC history",
                       root/"home-assistant_v2.db":b"Recorder",
                       root/"configuration.yaml":b"original YAML",
                       directory/"nexora.bindings.other":b"another entry",
                       directory/"other.integration":b"other integration"}
            for path,data in protected.items():
                path.write_bytes(data)
            owned=directory/"nexora.bindings.removed"
            corrupt=directory/"nexora.bindings.failed"
            owned.write_text(json.dumps(encode(saved)),encoding="utf-8")
            corrupt.write_bytes(b"not a valid snapshot")
            class Store:
                def __init__(self,hass,version,key,*,private,atomic_writes):
                    if version!=1 or not private or not atomic_writes:
                        raise AssertionError("Unexpected Store contract")
                    self.key=key
                    self.path=directory/key
                async def async_load(self):
                    return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else None
                async def async_save(self,data):
                    raise AssertionError("Unexpected binding write")
                async def async_remove(self):
                    removed.append(self.key)
                    self.path.unlink(missing_ok=True)
            store_module.Store=Store
            entries={eid:NS(entry_id=eid,domain="nexora") for eid in ("removed","failed","other")}
            async def job(fn,*args):
                return fn(*args)
            hass=NS(data={},state="running",config=NS(config_dir=tmp,time_zone="UTC"),
                    config_entries=NS(async_get_entry=entries.get),async_add_executor_job=job)
            with patch.dict(sys.modules,{"homeassistant":ha,"homeassistant.components":components,
                    "homeassistant.exceptions":exceptions,"homeassistant.core":core,
                    "homeassistant.helpers":helpers,"homeassistant.helpers.storage":store_module,
                    "nexora_menu_test.agent":a,"nexora_menu_test.independent_agent":module,name:integration}), \
                    patch.object(scanner,"async_scan",return_value=self.inventory):
                spec.loader.exec_module(integration)
                editor=provider_editor.get_editor(hass,"removed")
                # Load the existing store through the actual codec/editor.
                old_view=await editor.async_open()
                self.assertEqual(old_view.snapshot,saved)
                # Temporary unload closes the editor but preserves its bytes.
                await provider_editor.async_release_editor(hass,"removed")
                self.assertEqual(json.loads(owned.read_text()),encode(saved))
                self.assertEqual(removed,[])
                # An unloaded entry can still have an open options editor.
                reopened=provider_editor.get_editor(hass,"removed")
                await reopened.async_open()
                # Simulate HA 2026.11.3 removing the registry entry before
                # invoking the real integration removal hook.
                entry=entries.pop("removed")
                await integration.async_remove_entry(hass,entry)
                self.assertFalse(owned.exists())
                self.assertTrue(reopened._closed)
                self.assertNotIn("removed",hass.data["nexora_provider_editors"])
                with self.assertRaises(ValueError):
                    provider_editor.get_editor(hass,"removed")
                with self.assertRaises(RuntimeError):
                    await reopened.async_clear(old_view,"lights.living_ceiling")
                # Repeat removal of a missing store, and remove a never
                # initialized corrupt store without loading/decoding it.
                await integration.async_remove_entry(hass,entry)
                await integration.async_remove_entry(hass,entries.pop("failed"))
                self.assertFalse(corrupt.exists())
                for bad in ("../other","a/b","a.b"):
                    with self.assertRaises(ValueError):
                        await storage.async_remove_storage(hass,bad)
                self.assertEqual(removed,["nexora.bindings.removed","nexora.bindings.removed",
                                          "nexora.bindings.failed"])
                # Re-add under a new HA entry ID, never the deleted snapshot.
                entries["readded"]=NS(entry_id="readded",domain="nexora")
                fresh=provider_editor.get_editor(hass,"readded")
                self.assertEqual((await fresh.async_open()).snapshot,BindingSnapshot(0))
                self.assertFalse((directory/"nexora.bindings.readded").exists())
                self.assertEqual({path:path.read_bytes() for path in protected},protected)
                await provider_editor.async_release_editor(hass,"readded")
        print("RC1_REMOVE_MATRIX=exact private key; missing/corrupt store; stale editor rejected; fresh readd; protected files unchanged")


    async def test_rc1_continuous_entry_lifecycle_with_real_editor_and_store_key(self):
        """One entry, real integration hooks, isolated HA boundary doubles."""
        from copy import deepcopy
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from nexora_menu_test.core.bindings import BindingDisposition,BindingOrigin
        from nexora_menu_test.discovery import provider_editor,scanner
        from nexora_menu_test.discovery.storage import encode,decode
        a,conv,it,module=load_independent()
        name="nexora_menu_test.rc1_continuous_lifecycle"
        spec=importlib.util.spec_from_file_location(name,BASE/"__init__.py")
        integration=importlib.util.module_from_spec(spec)
        integration.__package__="nexora_menu_test"
        ha=ModuleType("homeassistant")
        components=ModuleType("homeassistant.components")
        components.conversation=conv
        exceptions=ModuleType("homeassistant.exceptions")
        exceptions.ConfigEntryError=type("ConfigEntryError",(Exception,),{})
        exceptions.ConfigEntryNotReady=type("ConfigEntryNotReady",(Exception,),{})
        core=ModuleType("homeassistant.core")
        core.CoreState=NS(starting="starting",running="running")
        helpers=ModuleType("homeassistant.helpers")
        store_module=ModuleType("homeassistant.helpers.storage")
        installed={}
        conv.async_set_agent=lambda hass,e,agent:installed.update({e.entry_id:agent})
        conv.async_get_agent=lambda hass,eid:installed.get(eid)
        conv.async_unset_agent=lambda hass,e:installed.pop(e.entry_id,None)
        conv.async_converse=AsyncMock(side_effect=AssertionError("Unexpected fallback"))
        entries={}
        events=[]
        fail_remove=False
        cid="lights.living_ceiling"
        light=next(b for b in self.snapshot.bindings if b.target.id=="native:"+cid)
        saved=BindingSnapshot(17,tuple(replace(b,name="测试灯具") if b==light else b
            for b in self.snapshot.bindings)+(group("home.family.爷爷",{},
            disposition=BindingDisposition.EXCLUDED),))
        self.assertEqual(len(saved.bindings),83)
        from nexora_menu_test.discovery.openings import plan_opening_migration
        migrated=plan_opening_migration(saved)
        self.assertEqual(migrated.revision,18)

        def entry(eid,options):
            e=NS(entry_id=eid,domain="nexora",data={**SET,"fallback_agent":"fallback"},
                 options=deepcopy(options),async_on_unload=lambda cb:None,
                 add_update_listener=lambda cb:(lambda:None))
            entries[eid]=e
            return e

        async def job(fn,*args):
            return fn(*args)

        async def ask(agent,query):
            u=NS(text=query,conversation_id="lifecycle",context=NS(user_id=None),
                 device_id=None,satellite_id=None,language="zh-CN",extra_system_prompt=None)
            return (await agent.async_process(u)).response

        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            directory=root/".storage"
            directory.mkdir()
            (root/"sgcc").mkdir()
            protected={root/"sgcc"/"sgcc_usage.db":b"external SGCC",
                       root/"home-assistant_v2.db":b"external Recorder",
                       root/"configuration.yaml":b"user YAML",
                       directory/"nexora.bindings.other":b"other entry",
                       directory/"other.integration":b"other integration"}
            for path,data in protected.items():
                path.write_bytes(data)

            class Store:
                def __init__(self,hass,version,key,*,private,atomic_writes):
                    if version!=1 or not private or not atomic_writes:
                        raise AssertionError("Unexpected Store contract")
                    self.key=key
                    self.path=directory/key

                async def async_load(self):
                    return json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else None

                async def async_save(self,data):
                    events.append(("save",self.key))
                    self.path.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")

                async def async_remove(self):
                    events.append(("remove",self.key))
                    if fail_remove:
                        raise OSError("Injected removal failure")
                    self.path.unlink(missing_ok=True)

            store_module.Store=Store
            hass=NS(data={},state="running",config=NS(config_dir=tmp,time_zone="UTC",
                    path=lambda *_:self.fail("Legacy YAML accessed")),
                    config_entries=NS(async_get_entry=entries.get,
                    async_update_entry=lambda *a,**kw:self.fail("Unexpected config rewrite")),
                    async_add_executor_job=job)
            old=entry("existing",self.options)
            old_path=directory/"nexora.bindings.existing"
            old_path.write_text(json.dumps(encode(saved),ensure_ascii=False),encoding="utf-8")
            original_bytes=old_path.read_bytes()
            original_config=deepcopy((old.data,old.options))
            with patch.dict(sys.modules,{"homeassistant":ha,"homeassistant.components":components,
                    "homeassistant.exceptions":exceptions,"homeassistant.core":core,
                    "homeassistant.helpers":helpers,"homeassistant.helpers.storage":store_module,
                    "nexora_menu_test.agent":a,"nexora_menu_test.independent_agent":module,name:integration}), \
                    patch.object(scanner,"async_scan",return_value=self.inventory):
                spec.loader.exec_module(integration)

                async def setup(e):
                    self.assertTrue(await integration.async_setup_entry(hass,e))
                    agent=installed[e.entry_id]
                    agent.clock=lambda:NOW
                    agent.reader_factory=lambda _:self.reader
                    return agent

                # Load existing schema-1 decisions, reload, then disable/re-enable.
                retired=[]
                for cycle in range(3):
                    agent=await setup(old)
                    editor=agent.runtime.editor
                    view=await editor.async_open()
                    self.assertEqual(view.snapshot,migrated)
                    self.assertEqual(decode(json.loads(old_path.read_text())),migrated)
                    if cycle==0:
                        self.assertNotEqual(old_path.read_bytes(),original_bytes)
                        migrated_bytes=old_path.read_bytes()
                    self.assertEqual(len(agent.menu.capabilities),443)
                    self.assertEqual(len(agent.menu.scenes),150)
                    for former,former_editor,former_view in retired:
                        self.assertIsNot(agent,former)
                        self.assertIsNot(editor,former_editor)
                        with self.assertRaises(ValueError):
                            await editor.async_clear(former_view,cid)
                    self.assertFalse(agent.menu.sessions)
                    self.assertFalse(agent.performance_snapshot()["stages"])
                    response=await ask(agent,"help")
                    self.assertTrue(response.speech)
                    self.assertTrue(await integration.async_unload_entry(hass,old))
                    self.assertTrue(agent.runtime.closed)
                    self.assertTrue(editor._closed)
                    self.assertFalse(agent.menu.sessions)
                    self.assertFalse(agent.menu.followups.contexts)
                    self.assertFalse(agent.ai_sessions.sessions)
                    self.assertNotIn(old.entry_id,installed)
                    self.assertNotIn(old.entry_id,hass.data["nexora_provider_editors"])
                    self.assertIn("查询配置已更新", (await ask(agent,"help")).speech)
                    with self.assertRaises(RuntimeError):
                        await editor.async_clear(view,cid)
                    self.assertEqual(old_path.read_bytes(),migrated_bytes)
                    self.assertEqual((old.data,old.options),original_config)
                    self.assertEqual(events,[("save","nexora.bindings.existing")])
                    retired.append((agent,editor,view))

                # HA removes the registry entry first. An I/O failure must not
                # report success or allow the removed editor to recreate data.
                stale=provider_editor.get_editor(hass,old.entry_id)
                stale_view=await stale.async_open()
                entries.pop(old.entry_id)
                fail_remove=True
                with self.assertRaises(OSError):
                    await integration.async_remove_entry(hass,old)
                self.assertTrue(stale._closed)
                self.assertEqual(old_path.read_bytes(),migrated_bytes)
                with self.assertRaises(ValueError):
                    provider_editor.get_editor(hass,old.entry_id)
                with self.assertRaises(RuntimeError):
                    await stale.async_clear(stale_view,cid)
                fail_remove=False
                # Explicit retry in the harness, not a claim of HA auto-retry.
                await integration.async_remove_entry(hass,old)
                self.assertFalse(old_path.exists())

                # New entry does not inherit settings or decisions. Discovery
                # is read-only until a new explicit, reviewed binding is saved.
                new=entry("readded",{})
                new_path=directory/"nexora.bindings.readded"
                agent=await setup(new)
                editor=agent.runtime.editor
                fresh=await editor.async_open()
                self.assertEqual(fresh.snapshot,BindingSnapshot(0))
                session=await agent.runtime.session(NOW)
                self.assertTrue(all(v.status=="hidden" for v in session.assessments.values()))
                self.assertFalse(new_path.exists())
                self.assertEqual(new.options,{})
                with self.assertRaises(ValueError):
                    await editor.async_clear(stale_view,cid)
                chosen=replace(light,origin=BindingOrigin.MANUAL)
                committed=await editor.async_save(fresh,chosen)
                self.assertEqual(committed.revision,1)
                self.assertEqual(len(committed.bindings),1)
                self.assertEqual(decode(json.loads(new_path.read_text())),committed)
                new_bytes=new_path.read_bytes()
                self.assertTrue(await integration.async_unload_entry(hass,new))
                again=await setup(new)
                self.assertEqual((await again.runtime.editor.async_open()).snapshot,committed)
                self.assertEqual(new_path.read_bytes(),new_bytes)
                self.assertFalse(old_path.exists())
                self.assertTrue(await integration.async_unload_entry(hass,new))
                self.assertFalse(installed)
                self.assertFalse(hass.data["nexora_provider_editors"])
                self.assertEqual(events,[("save","nexora.bindings.existing"),("remove","nexora.bindings.existing"),
                    ("remove","nexora.bindings.existing"),("save","nexora.bindings.readded")])
                self.assertEqual({path:path.read_bytes() for path in protected},protected)
        conv.async_converse.assert_not_awaited()
        print("RC1_CONTINUOUS_LIFECYCLE=load/reload/disable/enable/remove failure/retry/readd/explicit bind/reload; protected bytes unchanged")
