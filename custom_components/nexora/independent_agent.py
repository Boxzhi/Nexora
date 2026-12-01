"""Opt-in independent development entry, with an explicit admin boundary."""
from contextvars import ContextVar
from uuid import uuid4
from datetime import datetime
from zoneinfo import ZoneInfo
from .agent import NexoraAgent,intent
from .router import Route,RouteDecision
from .menu import Reply
from .data_access.ha_reader import HAEntityReader
from .executor import ExecutionResult

class IndependentAgent(NexoraAgent):
    def __init__(self,hass,entry_id,menu,fallback,runtime,*,reader_factory=HAEntityReader.from_hass,clock=None):
        super().__init__(hass,entry_id,menu,fallback)
        self.runtime=runtime
        self.reader_factory=reader_factory
        self.clock=clock or (lambda:datetime.now(ZoneInfo(hass.config.time_zone)))
        self._session=ContextVar("nexora_independent_request")

    async def _admin(self,u):
        uid=u.context.user_id
        if not uid:
            return False
        try:
            user=await self.hass.auth.async_get_user(uid)
            return user is not None and user.is_active and user.is_admin
        except Exception:
            return False

    async def async_process(self,u):
        if not await self._admin(u):
            return self._reply(u,u.conversation_id or uuid4().hex,"独立查询预览仅允许已认证的管理员使用。")
        try:
            session=await self.runtime.session(self.clock())
        except Exception:
            return self._reply(u,u.conversation_id or uuid4().hex,"独立查询配置暂不可用。")
        token=self._session.set(session)
        try:
            return await super().async_process(u)
        finally:
            self._session.reset(token)

    async def _request_environment(self,u):
        session=self._session.get()
        def visible(cap):
            a=session.assessments.get(cap.get("id"))
            return a is not None and a.status!="hidden"
        return frozenset(),visible,lambda _:None

    async def _prepare_capabilities(self,u,available):
        return None

    def _preflight(self,u,today):
        recognizer=self._session.get().recognizer
        def known(text):
            return recognizer.recognize(text,today).status!="unmatched"
        boundary=self.fallback_guard.classify(u.text,known)
        if boundary.kind in ("cancelled","compound","control"):
            return boundary.reply or "独立查询预览不执行设备控制。"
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
        if not await self._admin(u):
            return ExecutionResult(error="当前用户无权执行独立查询。")
        session=self._session.get()
        result=await self.runtime.execute(session,cap,reply,self.reader_factory(self.hass),intent.IntentResponse,u.language,current=current or (lambda:True))
        route={"LuxeLightQuery":"native_lights","LuxeApplianceQuery":"native_appliances","LuxeUtilityQuery":"native_utilities","LuxeHomeQuery":"native_home"}.get(cap.get("intent"),"independent")
        self._record(route,"completed" if result.error is None else "error",started)
        return result

    async def _async_fallback(self,u,cid,key,started):
        # Preview never delegates to potentially action-capable agents.
        self._record("guard","blocked",started)
        return self._reply(u,cid,"独立查询预览仅处理本地已注册的只读查询，请发送 help。")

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
        return {"registered":len(self.runtime.contracts),"counts":counts,"mode":"independent_preview",
                "native_mapping_initialized":rows is not None,"native_mapping_refresh_needed":True,
                "template_schema_verified":[],"details":details}
