"""Independent read-only queries; no Nexora-level caller identity restriction."""
from contextvars import ContextVar
from copy import copy
import re
from uuid import uuid4
from datetime import datetime
from zoneinfo import ZoneInfo
from .agent import NexoraAgent,intent
from .router import Route,RouteDecision
from .menu import Reply
from .data_access.ha_reader import HAEntityReader
from .independent import alias_options

class SessionUnavailable(Exception):
    pass

class IndependentAgent(NexoraAgent):
    def __init__(self,hass,entry_id,menu,fallback,runtime,*,reader_factory=HAEntityReader.from_hass,clock=None):
        super().__init__(hass,entry_id,menu,fallback)
        self.runtime=runtime
        self.reader_factory=reader_factory
        self.clock=clock or (lambda:datetime.now(ZoneInfo(hass.config.time_zone)))
        self._session=ContextVar("nexora_independent_request")

    async def async_process(self,u):
        # Caller admission belongs to the hosting HA/transport. Nexora treats
        # identified and unidentified requests alike; capability checks remain.
        # Begin the parent conversation generation before awaiting profile
        # loading. A slow earlier request must never supersede a later one.
        token=self._session.set(None)
        try:
            return await super().async_process(u)
        except SessionUnavailable:
            return self._reply(u,u.conversation_id or uuid4().hex,"独立查询配置暂不可用。")
        finally:
            self._session.reset(token)

    async def _request_environment(self,u):
        try:
            session=await self.runtime.session(self.clock())
        except Exception as err:
            raise SessionUnavailable() from err
        self._session.set(session)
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
        for label,_ in (*fixtures,*accounts):
            value=re.sub(r"\s+","",label.casefold())
            if value:
                terms.add(value)
        guard.terms=tuple(sorted(terms,key=lambda v:(-len(v),v)))
        def known(q):
            if session.recognizer.recognize(q,today).status!="unmatched":
                return True
            index=getattr(self.menu,"scene_language",None)
            return bool(index and index.match(q) or self.semantic.match(q,today=today) is not None
                        or self.planner and self.planner.plan(q,today).plan)
        return guard.classify(text,known)

    def _preflight(self,u,today):
        recognizer=self._session.get().recognizer
        boundary=self._boundary(u.text,today)
        if boundary.kind in ("cancelled","compound","control"):
            return boundary.reply or "Nexora 仅支持只读查询，不执行设备控制。"
        match=recognizer.recognize(u.text,today)
        if match.status not in ("matched","unmatched"):
            return "查询存在歧义、日期无效或未唯一注册，请明确查询对象及日期。"
        return None

    async def _native_registered_query(self,u,visible,today,available):
        match=self._session.get().recognizer.recognize(u.text,today)
        if match.status=="unmatched":
            return None
        if match.status!="matched":
            return RouteDecision(Route.LOCAL_REPLY,Reply("查询存在歧义、日期无效或未唯一注册，请明确查询对象及日期。"),"local_native")
        if match.capability not in self.menu.capabilities or not self.menu._available(match.capability,visible):
            return RouteDecision(Route.LOCAL_REPLY,Reply("该查询当前不可用，请发送 help。"),"local_native")
        return RouteDecision(Route.LOCAL_QUERY,self.menu._query(match.capability,dict(match.params)),"local_native")

    def _native_backend(self,cap):
        return ("independent",self.runtime) if cap.get("id") in self.runtime.contracts else None

    async def _execute_registered(self,cap,reply,u,get_state,started,*,current=None):
        session=self._session.get()
        result=await self.runtime.execute(session,cap,reply,self.reader_factory(self.hass),intent.IntentResponse,u.language,current=current or (lambda:True))
        route={"LuxeLightQuery":"native_lights","LuxeApplianceQuery":"native_appliances","LuxeUtilityQuery":"native_utilities","LuxeHomeQuery":"native_home"}.get(cap.get("intent"),"independent")
        self._record(route,"completed" if result.error is None else "error",started)
        return result

    async def _async_fallback(self,u,cid,key,started):
        # Delegate ordinary conversations through the original isolated AI
        # conversation mechanism. Never delegate local/control/ambiguous
        # requests or expose bindings, read results, or local chat history.
        session=self._session.get()
        if not self.runtime.current(session):
            return self._reply(u,cid,"查询配置已更新，请重新发送。")
        boundary=self._boundary(u.text,session.now.date())
        if boundary.kind!="delegate" or session.recognizer.recognize(u.text,session.now.date()).status!="unmatched":
            self._record("guard","blocked",started)
            return self._reply(u,cid,boundary.reply or "该本地查询或控制请求不可转发，请发送 help。")
        result=await super()._async_fallback(u,cid,key,started)
        if not self.runtime.current(session):
            self.ai_sessions.fail(key)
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
                "native_mapping_initialized":rows is not None,"native_mapping_refresh_needed":True,
                "template_schema_verified":[],"details":details}
