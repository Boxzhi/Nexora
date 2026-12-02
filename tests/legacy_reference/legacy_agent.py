"""Migration-only execution adapter for installations not yet cut over.

Do not import this module from the independent agent or normal native setup.
"""
import asyncio
import logging
from .agent import ConversationRouter
from .legacy_resolver import Resolver
from .binding_extractor import BindingExtractor
from .intent_executor import _slots_match, execute_readonly
from .router import Route, RouteDecision
from .diagnostic_ids import BUILTIN_IDS
from homeassistant.components import conversation
from homeassistant.helpers import intent
try:
    from homeassistant.components.intent_script.helpers import ScriptIntentHandler
except ImportError:
    ScriptIntentHandler=None

_LOGGER = logging.getLogger(__name__)

class NexoraAgent(ConversationRouter):
    """Legacy compatibility adapter; only constructed for unmigrated entries."""

    def __init__(self,hass,entry_id,menu,fallback,bindings=None):
        super().__init__(hass,entry_id,menu,fallback)
        self.native_lights = None  # opt-in alpha execution backend
        self.native_appliances = None
        self.native_utilities = None
        self.native_home = None
        self.resolver = Resolver(bindings)
        self.resolver.extractor = BindingExtractor()
        self._resolve_lock = asyncio.Lock()

    def _handler(self, name):
        for h in intent.async_get(self.hass):
            if h.intent_type == name and type(h) is ScriptIntentHandler and "speech" in h.config and not any(k in h.config for k in ("action", "reprompt", "card")):
                return h
        return None

    async def _prepare_capabilities(self, u, available):
        # Menu or recognized light queries trigger a lazy mapping refresh. Never execute
        # intent scripts for capability detection, or perform supplier I/O.
        if not self.resolver.needs_refresh(u.language):
            return
        async with self._resolve_lock:
            if not self.resolver.needs_refresh(u.language):
                return
            targets={}
            try:
                native=conversation.async_get_agent(self.hass,"conversation.home_assistant")
                recognize=getattr(native,"async_recognize_intent",None)
                triggers=getattr(native,"_trigger_intents_config",None)
                if callable(recognize) and isinstance(triggers,dict) and not triggers.get("intents"):
                    async with asyncio.timeout(3):
                        for cap in self.menu.capabilities.values():
                            if cap["intent"] not in available or cap.get("native_slots")!={"luxe_light_id":"light"} or cap["slots"].get("light_query")!="single_state":
                                continue
                            probe=conversation.ConversationInput(text=cap["sentence"],context=u.context,conversation_id=None,device_id=u.device_id,satellite_id=u.satellite_id,language=u.language,agent_id="conversation.home_assistant")
                            result=await recognize(probe,strict_intents_only=True)
                            if result is not None and not result.unmatched_entities and result.intent.name==cap["intent"]:
                                slots={x.name:x.value for x in result.entities_list}
                                if len(slots)==len(result.entities_list) and _slots_match(slots,cap["slots"],cap["native_slots"]):
                                    targets[cap["category"]]=slots["luxe_light_id"]
            except Exception:
                _LOGGER.debug("Nexora capability mapping deferred",exc_info=True)
            self.resolver.replace_targets(u.language,targets)

    def capability_snapshot(self):
        """Administrator diagnostic: no entity IDs, state values or templates.

        Native mappings are those from the last normal query/menu refresh.
        Downloading diagnostics itself does not recognize or execute intents.
        """
        available={h.intent_type for h in intent.async_get(self.hass)
                   if type(h) is ScriptIntentHandler and "speech" in h.config
                   and not any(k in h.config for k in ("action","reprompt","card"))}
        get_state=getattr(getattr(self.hass,"states",None),"get",lambda _:None)
        counts={"visible":0,"temporary":0,"hidden":0}
        details=[]
        for cid,cap in self.menu.capabilities.items():
            result=(self.resolver.assess(cap,get_state) if cap["intent"] in available
                else {"status":"hidden","reasons":[{"code":"intent_not_registered_readonly"}]})
            counts[result["status"]]+=1
            if result["status"]!="visible" or result["reasons"]:
                # Only built-in semantic IDs; omit user-provided catalog
                # labels and entity IDs. Custom IDs are not included.
                if cid in BUILTIN_IDS:
                    details.append({"capability":cid,**result})
                else:
                    details.append(result)
        return {"registered":sum(counts.values()),"counts":counts,
                "native_mapping_initialized":self.resolver.language is not None,
                "native_mapping_refresh_needed":self.resolver.needs_refresh(self.resolver.language),
                "template_schema_verified":sorted(self.resolver.extractor.data),
                "details":details}

    async def _native_registered_query(self,u,visible,today,available):
        """Preserve exact registered native queries, without executing actions.

        Native recognition follows explicit menu and context handling.
        The result must uniquely identify a registered capability, and the
        canonical query is independently validated by the read-only executor.
        """
        from .menu import PARAMETERS, parse_parameter
        # Fixed-slot native synonyms must not regress when AI fallback is guarded.
        from .semantic import INTENTS
        candidates=[c for c in self.menu.capabilities.values()
                    if c.get("intent") in INTENTS and c.get("sentence")
                    and (not c.get("parameter") or
                         (c.get("parameter") in PARAMETERS and c.get("intent")=="LuxeUtilityQuery"))]
        if not candidates:
            return None
        try:
            native=conversation.async_get_agent(self.hass,"conversation.home_assistant")
            recognize=getattr(native,"async_recognize_intent",None)
            triggers=getattr(native,"_trigger_intents_config",None)
            if not callable(recognize) or not isinstance(triggers,dict) or triggers.get("intents"):
                return None
            probe=conversation.ConversationInput(text=u.text,context=u.context,conversation_id=None,
                device_id=u.device_id,satellite_id=u.satellite_id,language=u.language,agent_id="conversation.home_assistant")
            async with asyncio.timeout(3):
                result=await recognize(probe,strict_intents_only=True)
            if result is None or result.intent.name not in INTENTS:
                return None
            from .menu import Reply
            def unresolved():
                return RouteDecision(Route.LOCAL_REPLY,Reply("已识别为本地查询，但查询参数不一致或未唯一注册，无法确认实际数据。请明确查询对象和指标，或发送 help。"),"local_native")
            if result.unmatched_entities:
                return unresolved()
            slots={item.name:item.value for item in result.entities_list}
            if len(slots)!=len(result.entities_list):
                return unresolved()
            if result.intent.name=="LuxeLightQuery" and "luxe_light_id" in slots:
                await self._prepare_capabilities(u,available)
            matches=[]
            for cap in candidates:
                if cap["intent"]!=result.intent.name:
                    continue
                if not cap.get("parameter"):
                    if not _slots_match(slots,cap["slots"],cap.get("native_slots",{})):
                        continue
                    if cap.get("native_slots"):
                        # Match the original recognized entity, not merely its domain.
                        if self.resolver.targets.get(cap["category"])!=slots.get("luxe_light_id"):
                            continue
                    matches.append((cap,{}))
                    continue
                fields=PARAMETERS[cap["parameter"]]
                mapping=cap["parameter_slots"]
                values=[]
                for field in fields:
                    value=slots.get(mapping[field])
                    if type(value) is int:
                        values.append(str(value))
                    elif type(value) is str and value.isascii() and value.isdigit():
                        values.append(value)
                    else:
                        break
                if len(values)!=len(fields):
                    continue
                try:
                    params=parse_parameter(cap["parameter"],"-".join(values),today,
                        base_year=today.year-1 if cap.get("parameter_year_offset")==-1 else today.year)
                except ValueError:
                    continue
                expected={**cap["slots"],**{mapping[k]:v for k,v in params.items()}}
                if _slots_match(slots,expected,cap.get("native_slots",{})):
                    matches.append((cap,params))
            if len(matches)!=1:
                return unresolved()
            cap,params=matches[0]
            if not self.menu._available(cap["id"],visible):
                from .menu import Reply
                return RouteDecision(Route.LOCAL_REPLY,Reply("该查询当前不可用，请发送 help。"),"local_native")
            return RouteDecision(Route.LOCAL_QUERY,self.menu._query(cap["id"],params),"local_native")
        except Exception:
            return None

    def _native_backend(self,cap):
        for name,backend in (("native_lights",self.native_lights),
                             ("native_appliances",self.native_appliances),
                             ("native_utilities",self.native_utilities),
                             ("native_home",self.native_home)):
            if backend is not None and backend.owns(cap.get("id")):
                return name,backend
        return None

    async def _execute_registered(self,cap,reply,u,get_state,started,*,current=None):
        # Both menu/scene and single-query routes share the native dispatch.
        selected=self._native_backend(cap)
        if selected is not None:
            name,backend=selected
            result=await backend.async_execute(self.hass,self.resolver,cap,reply,
                u.language,intent.IntentResponse,current=current or (lambda:True))
            self._record(name,"completed" if result.error is None else "error",started)
            return result
        kwargs={} if current is None else {"current":current}
        return await execute_readonly(hass=self.hass,conversation_api=conversation,intent_api=intent,
            handler_for=self._handler,resolver=self.resolver,cap=cap,reply=reply,u=u,
            get_state=get_state,logger=_LOGGER,**kwargs)

    async def _request_environment(self,u):
        handlers=[h for h in intent.async_get(self.hass)
                  if type(h) is ScriptIntentHandler and "speech" in h.config
                  and not any(k in h.config for k in ("action","reprompt","card"))]
        available={h.intent_type for h in handlers}
        changed=self.resolver.extractor.refresh(handlers)
        if "LuxeLightQuery" in changed:
            self.resolver.targets.clear()
            self.resolver.modes.clear()
            self.resolver.invalidate()
        from .menu import HELP,BACK,NEXT,PREV,PATH_RE
        text,alias,_,scene_id=self._navigation(u)
        if text in HELP|BACK|NEXT|PREV or alias or scene_id or PATH_RE.fullmatch(text) or self.menu.followups.is_followup_message(text.rstrip("？?。！!").strip()):
            await self._prepare_capabilities(u,available)
        get_state=getattr(getattr(self.hass,"states",None),"get",lambda _:None)
        def visible(cap):
            # Re-evaluate after a lazy light mapping refresh.
            return cap["intent"] in available and self.resolver.status(cap,get_state)!="hidden"
        return available,visible,get_state
