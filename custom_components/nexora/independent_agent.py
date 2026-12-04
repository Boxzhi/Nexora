"""Independent read-only queries; no Nexora-level caller identity restriction."""
import asyncio
from contextvars import ContextVar
from copy import copy
import re
from uuid import uuid4
from datetime import datetime
from zoneinfo import ZoneInfo
from .agent import ConversationRouter,intent
from .router import Route,RouteDecision
from .menu import Reply,opening_menu,opening_allowed,opening_language,opening_aliases,opening_control
from .data_access.ha_reader import HAEntityReader
from .independent import alias_options,curtain_aliases
from .natural_language import surface
from .followup import OTHER_ACCOUNT
from .performance import Performance,collect,phase,measured,failure
from .reply_format import polish_native_reply, polish_local_reply
from .transport_format import format_query_text

class SessionUnavailable(Exception):
    pass

class IndependentAgent(ConversationRouter):
    def __init__(self,hass,entry_id,menu,fallback,runtime,*,reader_factory=HAEntityReader.from_hass,clock=None):
        super().__init__(hass,entry_id,menu,fallback)
        self.runtime=runtime
        self.performance=Performance()
        self.reader_factory=reader_factory
        self.clock=clock or (lambda:datetime.now(ZoneInfo(hass.config.time_zone)))
        self._session=ContextVar("nexora_independent_request")
        self._evidence=ContextVar("nexora_request_evidence",default=None)
        self._requests=set()
        self._opening_contexts={}

    def _closed_reply(self,u):
        result=self._reply(u,u.conversation_id or uuid4().hex,"查询配置已更新，请重新发送。")
        return self._attach_evidence(result,{"events":[],"capabilities":[]})

    async def async_close(self):
        """Invalidate this agent and cancel only request tasks it owns.

        A connector may not cooperate with cancellation; never block unload
        indefinitely and never accept a late result from the closed runtime.
        """
        self.runtime.closed=True
        backend=getattr(self.runtime,"presence_backend",None)
        if backend is not None:
            backend.close()
        self.menu.sessions.clear()
        self._opening_contexts.clear()
        self.menu.followups.contexts.clear()
        self.menu.followups.clarifications.clear()
        self.menu.followups.generations.clear()
        if self.query_context is not None:
            self.query_context.entries.clear()
        self.ai_sessions.sessions.clear()
        self.ai_sessions.rejected_ids.clear()
        self.ai_sessions.active.clear()
        tasks=tuple(self._requests)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.wait(tasks,timeout=1)

    async def async_process(self,u):
        if self.runtime.closed:
            return self._closed_reply(u)
        task=asyncio.create_task(self._process_request(u))
        self._requests.add(task)
        try:
            result=await task
            return self._closed_reply(u) if self.runtime.closed else result
        except asyncio.CancelledError:
            # Cancellation requested by HA's caller must still propagate.
            caller=asyncio.current_task()
            if self.runtime.closed and caller is not None and not caller.cancelling():
                return self._closed_reply(u)
            raise
        finally:
            self._requests.discard(task)

    async def _process_request(self,u):
        # Caller admission belongs to the hosting HA/transport. Nexora treats
        # identified and unidentified requests alike; capability checks remain.
        # Begin the parent conversation generation before awaiting profile
        # loading. A slow earlier request must never supersede a later one.
        token=self._session.set(None)
        overlay=getattr(self.menu,"opening_overlay",None)
        overlay_token=overlay.set(None) if overlay is not None else None
        evidence={"events":[],"capabilities":[],"presentation":{}}
        trace_token=self._evidence.set(evidence)
        try:
            with collect(self.performance),phase("request"):
                try:
                    result=await super().async_process(u)
                except SessionUnavailable:
                    result=self._reply(u,u.conversation_id or uuid4().hex,"独立查询配置暂不可用。")
                return self._attach_evidence(result,evidence,query=u.text)
        finally:
            self._evidence.reset(trace_token)
            self._session.reset(token)
            if overlay is not None:
                overlay.reset(overlay_token)

    def performance_snapshot(self):
        return self.performance.snapshot()

    def _record(self,route,status,started):
        super()._record(route,status,started)
        evidence=self._evidence.get()
        if evidence is not None:
            evidence["events"].append((route,status))

    def _attach_evidence(self,result,evidence,*,query=""):
        """Per-response, non-persistent evidence. Never infer route from speech.

        Preserve metadata; polish only verified Native presentation. Only the built-in independent
        dispatch may claim Native execution; a delegated reply cannot supply
        Nexora's evidence. Unsupported response metadata stays unverified.
        """
        events=evidence["events"]
        caps=evidence["capabilities"]
        if any(route=="ai" for route,_ in events):
            route="ai" if ("ai","completed") in events else "ai_error"
        elif caps:
            failed=any(status=="error" for _,status in events) or any(c["status"]!="completed" for c in caps)
            route="native_error" if failed else "native"
        elif ("guard","blocked") in events:
            route="guard"
        else:
            route="local_reply"
        response=result.response
        data=response.as_dict()
        speech=data.get("speech")
        if not isinstance(speech,dict) or set(speech)!={"plain"}:
            return result
        plain=speech["plain"]
        if not isinstance(plain,dict) or not isinstance(plain.get("speech"),str):
            return result
        extra=plain.get("extra_data")
        if extra is not None and not isinstance(extra,dict):
            return result
        metadata=dict(extra or {})
        metadata["nexora_execution"]={"schema":1,"mode":"independent_native","route":route,
                                      "capabilities":list(caps)}
        value=plain["speech"]
        if route=="native" and data.get("response_type")=="action_done":
            cid=result.conversation_id
            raw=value.replace("\u2028","\n") if isinstance(cid,str) and cid.startswith("wechat:") else value
            session=self._session.get(None)
            polished=polish_native_reply(raw,[c["id"] for c in caps],
                                         presentation=evidence.get("presentation",{}),
                                         now=session.now if session is not None else None)
            if polished!=raw:
                value=format_query_text(cid,polished)
        elif route in {"guard","local_reply"}:
            value=polish_local_reply(value,query)
        response.async_set_speech(value,extra_data=metadata)
        return result

    async def _request_environment(self,u):
        try:
            session=await self.runtime.session(self.clock())
        except Exception as err:
            failure('session_unavailable')
            raise SessionUnavailable() from err
        self._session.set(session)
        overlay=getattr(self.menu,"opening_overlay",None)
        if overlay is not None and "scene.home.access" in self.menu.items:
            overlay.set(opening_menu(session.profile))
        def visible(cap):
            a=session.assessments.get(cap.get("id"))
            return a is not None and a.status!="hidden"
        return frozenset(),visible,lambda _:None

    async def _prepare_capabilities(self,u,available):
        return None

    def _request_current(self,key,generation):
        session=self._session.get()
        return super()._request_current(key,generation) and session is not None and self.runtime.current(session)

    def _today(self):
        return self._session.get().now.date()

    def _boundary(self,text,today):
        session=self._session.get()
        guard=copy(self.fallback_guard)
        fixtures,accounts=alias_options(session.profile,self.runtime.settings)
        terms=set(guard.terms)
        for label,_ in (*fixtures,*accounts,*curtain_aliases(session.profile)):
            value=re.sub(r"\s+","",label.casefold())
            if value:
                terms.add(value)
        terms.update(opening_aliases(session.profile.home.data))
        guard.terms=tuple(sorted(terms,key=lambda v:(-len(v),v)))
        account_terms=set(guard.account_terms)
        account_terms.update(re.sub(r"\s+","",label.casefold()) for label,_ in accounts if label.strip())
        guard.account_terms=tuple(sorted(account_terms,key=lambda v:(-len(v),v)))
        def known(q):
            if opening_language(session.profile.home.data,q) is not None:
                return True
            if measured('recognition',session.recognizer.recognize,q,today).status!="unmatched":
                return True
            index=getattr(self.menu,"scene_language",None)
            return bool(index and measured('recognition',index.match,q) or measured('recognition',self.semantic.match,q,today=today) is not None
                        or self.planner and measured('recognition',self.planner.plan,q,today).plan)
        return guard.classify(text,known)

    @staticmethod
    def _recognition_issue(match):
        if match.status=="invalid_date":
            return ("查询日期无效：不能查询未来日期。" if match.date_error=="future"
                    else "查询日期无效，请检查年月日。")
        if match.status=="ambiguous":
            return "查询存在歧义，请明确查询对象及指标。"
        return "当前未唯一匹配已注册查询，请明确查询对象及日期。"

    def _preflight(self,u,today):
        recognizer=self._session.get().recognizer
        boundary=self._boundary(u.text,today)
        if opening_control(self._session.get().profile.home.data,u.text) or boundary.kind in ("cancelled","compound","control"):
            return boundary.reply or "Nexora 仅支持只读查询，不执行设备控制。"
        match=measured('recognition',recognizer.recognize,u.text,today)
        if match.status not in ("matched","unmatched"):
            return self._recognition_issue(match)
        return None

    def _take_opening_context(self,key):
        now=self.menu.clock()
        for k,entry in tuple(self._opening_contexts.items()):
            if entry[2]<=now:
                self._opening_contexts.pop(k,None)
        return self._opening_contexts.pop(key,None)

    def _opening_query(self,u,key,prior,today):
        from .menu import RESERVED,PATH_RE
        session=self._session.get()
        value=surface(u.text)
        if value in RESERVED or value.isdecimal() or PATH_RE.fullmatch(value):
            return None
        pending=self.menu.sessions.get(key)
        if pending and pending.pending:
            return None
        data=session.profile.home.data
        focus=prior[1] if prior and prior[0]==session.profile.revision else None
        result=opening_language(data,u.text,focus)
        if result is None:
            return None
        match=session.recognizer.recognize(u.text,today)
        if match.status=="matched" and not match.capability.startswith(("home.access.curtains.","home.access.door.windows_","home.devices.lid_")):
            return Reply("查询对象存在歧义，请明确设备名称或通过菜单选择。")
        return result

    def _account_followup(self,u,key,visible,today):
        # Exact account-only ellipsis; never strip a prefix from a complete
        # query or from a command. Preserve pending menu parameter handling.
        pending=self.menu.sessions.get(key)
        if pending and pending.pending:
            return None
        value=surface(u.text)
        if not value.endswith("呢"):
            return None
        _,aliases=alias_options(self._session.get().profile,self.runtime.settings)
        names={}
        for label,target in aliases:
            names.setdefault(surface(label),set()).add(target)
        raw=value[:-1].strip()
        targets=names.get(raw)
        alternate=value in OTHER_ACCOUNT
        if targets is None and not alternate:
            for prefix in ("那么","那"):
                if raw.startswith(prefix):
                    rest=raw[len(prefix):].lstrip(" ，,")
                    targets=names.get(rest)
                    alternate=rest+"呢" in OTHER_ACCOUNT
                    break
        if targets is None and not alternate:
            return None
        result=self.menu.followups.switch_account(key,targets or set(),visible,today,alternate=alternate)
        if not isinstance(result,str):
            return self.menu._query(result.capability,dict(result.params))
        self.menu.followups.clear(key)
        return Reply(result)

    async def _native_registered_query(self,u,visible,today,available):
        match=measured('recognition',self._session.get().recognizer.recognize,u.text,today)
        if match.status=="unmatched":
            return None
        if match.status!="matched":
            return RouteDecision(Route.LOCAL_REPLY,Reply(self._recognition_issue(match)),"local_native")
        if match.capability not in self.menu.capabilities or not self.menu._available(match.capability,visible):
            return RouteDecision(Route.LOCAL_REPLY,Reply("该查询当前不可用，请发送 help。"),"local_native")
        return RouteDecision(Route.LOCAL_QUERY,self.menu._query(match.capability,dict(match.params)),"local_native")

    def _native_backend(self,cap):
        return ("independent",self.runtime) if cap.get("id") in self.runtime.contracts else None

    async def _execute_opening_query(self,reply,u,cid,key,generation,started):
        from .menu import Reply
        self.menu.followups.clear(key)
        current=lambda:self._request_current(key,generation)
        session=self._session.get()
        if (not isinstance(reply,Reply) or not isinstance(reply.opening,tuple) or len(reply.opening)!=2
                or not current() or not opening_allowed(session.profile.home.data,*reply.opening)):
            return self._reply(u,cid,"开合设备配置已更新，请发送 help 刷新菜单。")
        query,target=reply.opening
        # Generic execution evidence, never a capability per entity.
        capability={"curtains":"home.access.curtains.curtains_all",
                    "windows":"home.access.door.windows_all",
                    "opening_doors":"home.opening.doors",
                    "opening_other":"home.opening.other",
                    "opening_state":"home.opening.state","opening_position":"home.opening.position",
                    "opening_all":"home.opening.all","opening_open":"home.opening.open",
                    "windows_open":"home.opening.windows_open"}[query]
        item={"id":capability,"status":"error"}
        evidence=self._evidence.get()
        if evidence is not None:
            evidence["capabilities"].append(item)
        with phase("native_execute"):
            result=await self.runtime.execute_opening(session,query,target,self.reader_factory(self.hass),
                                  intent.IntentResponse,u.language,current=current)
        if result.error is not None:
            self._record("native_home","error",started)
            return self._reply(u,cid,result.error)
        if not current():
            self._record("native_home","error",started)
            return self._reply(u,cid,"查询会话或设备绑定已更新，请重新发送。")
        item["status"]="completed"
        if query in ("opening_state","opening_position"):
            while len(self._opening_contexts)>=self.menu.max_sessions:
                self._opening_contexts.pop(next(iter(self._opening_contexts)))
            self._opening_contexts[key]=(session.profile.revision,(query,target),self.menu.clock()+self.menu.ttl)
        self._record("native_home","completed",started)
        if evidence is not None and result.presentation:
            evidence["presentation"][capability]=result.presentation
        return self._reply(u,cid,result.response.as_dict()["speech"]["plain"]["speech"],query=True)

    async def _execute_registered(self,cap,reply,u,get_state,started,*,current=None):
        session=self._session.get()
        evidence=self._evidence.get()
        item=None
        if evidence is not None and cap.get("id") in self.runtime.contracts:
            # Record the actual dispatch order, not completion order: parallel
            # reads (including Recorder) may finish in a different sequence.
            # Fail closed until the registered executor reports success.
            item={"id":cap["id"],"status":"error"}
            evidence["capabilities"].append(item)
        with phase("native_execute"):
            result=await self.runtime.execute(session,cap,reply,self.reader_factory(self.hass),intent.IntentResponse,u.language,current=current or (lambda:True))
        route={"LuxeLightQuery":"native_lights","LuxeApplianceQuery":"native_appliances","LuxeUtilityQuery":"native_utilities","LuxeHomeQuery":"native_home"}.get(cap.get("intent"),"independent")
        status="completed" if result.error is None else "error"
        if item is not None:
            item["status"]=status
            if status=="completed" and getattr(result,"presentation",None):
                evidence.setdefault("presentation",{})[cap["id"]]=result.presentation
        self._record(route,status,started)
        return result

    async def _async_fallback(self,u,cid,key,started):
        # Delegate ordinary conversations through the original isolated AI
        # conversation mechanism. Never delegate local/control/ambiguous
        # requests or expose bindings, read results, or local chat history.
        session=self._session.get()
        if not self.runtime.current(session):
            return self._reply(u,cid,"查询配置已更新，请重新发送。")
        boundary=self._boundary(u.text,session.now.date())
        if boundary.kind!="delegate" or measured('recognition',session.recognizer.recognize,u.text,session.now.date()).status!="unmatched":
            self._record("guard","blocked",started)
            return self._reply(u,cid,boundary.reply or "该本地查询或控制请求不可转发，请发送 help。")
        result=await super()._async_fallback(u,cid,key,started)
        if not self.runtime.current(session):
            self.ai_sessions.fail(key)
            if self.runtime.closed:
                self.ai_sessions.sessions.clear()
                self.ai_sessions.rejected_ids.clear()
            return self._reply(u,cid,"查询配置已更新，请重新发送。")
        return result

    def capability_snapshot(self):
        rows=self.runtime.last_assessments
        counts={"visible":0,"temporary":0,"hidden":0}
        details=[]
        if rows is None:
            counts["hidden"]=len(self.runtime.contracts)
        else:
            for cid,a in rows.items():
                counts[a.status]+=1
                if a.status!="visible" or a.partial:
                    details.append({"capability":cid,"status":a.status,"reason":a.reason,"partial":a.partial})
        return {"registered":len(self.runtime.contracts),"counts":counts,"mode":"independent_native",
                "native_mapping_initialized":rows is not None,
                "native_mapping_refresh_needed":self.runtime.mapping_refresh_needed(),
                "native_mapping_refresh_policy":"per_request",
                "native_mapping_snapshot":"last_completed_assessment",
                "details":details}
