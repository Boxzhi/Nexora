"""Independent entry runtime: no HA sentence recognition or intent execution."""
import asyncio
from dataclasses import dataclass
from types import MappingProxyType
from datetime import datetime
from time import monotonic
from functools import partial
from .registered_recognition import RegisteredRecognizer
from .recognition import literal
from .discovery.provider_profiles import catalog,availability,coverage_note
from .providers.utilities.history_sources import HistorySources
from .providers.utilities.history_audit import config_from_options
from .providers.utilities import contract as uc,provider as up
from .providers.home import contract as hc,provider as hp,family as hf
from .providers.home.presence_backend import PresenceBackend
from .providers.lights.contract import request_for as light_request
from .providers.lights.render import render as light_render
from .providers.appliances.provider import request_for as app_request
from .providers.appliances.provider import ApplianceProvider,render as app_render
from .core.execution import ExecutionContext,QuerySuperseded
from .core.registry import CapabilityRegistry
from .core.models import QueryPlan,QueryStep
from .core.quality import QueryStatus
from .data_access.ha_reader import HAEntityReader
from .menu import PARAMETERS,parse_parameter
from .executor import ExecutionResult
from .performance import phase,failure

KEYS=("id","category","intent","read_only","slots","sentence","parameter","parameter_slots",
      "parameter_year_offset","native_slots")

def alias_options(profile,settings):
    fixtures=[];accounts=[]
    def add(rows,label,target):
        try:
            literal(label)
        except (ValueError,TypeError):
            return
        rows.append((label,target))
    for cid,(label,_) in profile.groups.items():
        if cid.startswith("lights."):
            add(fixtures,label,"lights.fixtures."+cid.split(".")[-1])
        elif cid.startswith("utility.e."):
            add(accounts,label.removesuffix("电费"),cid[-1])
    for key,target in (("primary_label","j"),("secondary_label","l"),("secondary","l")):
        add(accounts,settings.get(key,""),target)
    return tuple(sorted(set(fixtures))),tuple(sorted(set(accounts)))

def curtain_aliases(profile):
    return tuple(sorted((label,cid.split(".")[-1]) for cid,(label,_) in profile.groups.items()
                        if cid.startswith("home.curtain.")))

@dataclass(frozen=True,slots=True)
class Session:
    profile:object
    assessments:object
    recognizer:object
    history:object
    now:datetime

class IndependentRuntime:
    def __init__(self,editor,settings,options,sources,contracts,utility_contracts,home_contracts,recognizer_factory=RegisteredRecognizer,*,index_executor=None,presence_backend=None):
        self.editor=editor
        self.settings=dict(settings)
        self.config=config_from_options(options)
        self.sources=sources
        if sources.config!=self.config:
            raise ValueError("History configuration mismatch")
        self.contracts=contracts
        self.utility_contracts=utility_contracts
        self.home_contracts=home_contracts
        self._recognizer_factory=recognizer_factory
        self._index_executor=index_executor
        self._alias_key=None
        self._recognizer=None
        self._lock=asyncio.Lock()
        self.last_assessments=None
        self.last_assessed_revision=None
        self.closed=False
        self.presence_backend=presence_backend

    @classmethod
    def from_hass(cls,hass,entry,editor,settings):
        config=config_from_options(entry.options)
        return cls(editor,settings,entry.options,HistorySources.from_hass(hass,config),catalog(),uc.registry(),hc.registry(),index_executor=hass.async_add_executor_job,
                   presence_backend=PresenceBackend.from_hass(hass))

    async def session(self,now):
        if self.closed:
            raise ValueError("Runtime closed")
        with phase('profile'):
            profile=await self.editor.async_profiles(history_config=self.config)
        key=(*alias_options(profile,self.settings),curtain_aliases(profile))
        async with self._lock:
            if key!=self._alias_key:
                build=partial(self._recognizer_factory,fixture_aliases=key[0],account_aliases=key[1],**({'curtain_aliases':key[2]} if key[2] else {}))
                with phase('recognizer_index'):
                    index=await self._index_executor(build) if self._index_executor else build()
                self._recognizer=index
                self._alias_key=key
            recognizer=self._recognizer
        if self.closed or self.editor.storage.snapshot.revision!=profile.revision:
            raise ValueError("Runtime or binding revision changed")
        with phase('availability'):
            assessments=availability(profile,self.contracts)
        self.last_assessments=assessments
        self.last_assessed_revision=profile.revision
        return Session(profile,assessments,recognizer,self.sources.session(),now)

    def mapping_refresh_needed(self):
        """Binding-revision staleness, not live state freshness.

        Every request still projects the current inventory. Diagnostics do
        not scan the registry, load storage, or read supplier data.
        """
        try:
            return (self.closed or self.last_assessments is None
                    or self.last_assessed_revision!=self.editor.storage.snapshot.revision)
        except (RuntimeError,ValueError):
            return True

    def current(self,session):
        try:
            return not self.closed and self.editor.storage.snapshot.revision==session.profile.revision
        except (RuntimeError,ValueError):
            return False

    def validate(self,session,cap,reply):
        expected=self.contracts.get(cap.get("id"))
        if expected is None or any(cap.get(k)!=expected.get(k) for k in KEYS):
            raise ValueError("Untrusted capability")
        fixed=expected["slots"];mapping=expected.get("parameter_slots",{})
        actual=reply.slots
        if reply.capability!=expected["id"] or set(actual)!=set(fixed)|set(mapping.values()):
            raise ValueError("Unexpected slots")
        if any(type(actual[k]) is not type(v) or actual[k]!=v for k,v in fixed.items()):
            raise ValueError("Changed fixed slots")
        if mapping:
            fields=PARAMETERS[expected["parameter"]]
            params={k:actual[mapping[k]] for k in fields}
            if any(type(v) is not int for v in params.values()):
                raise ValueError("Invalid date type")
            checked=parse_parameter(expected["parameter"],"-".join(str(params[k]) for k in fields),
                session.now.date(),base_year=session.now.year+expected.get("parameter_year_offset",0))
            if checked!=params:
                raise ValueError("Invalid date")
        result=session.assessments[expected["id"]]
        if result.status=="hidden" or not result.readable:
            return result
        return result

    async def execute_opening(self,session,query,target,reader,response_factory,language,*,current):
        """Fixed read-only query kinds; dynamic targets must be in this profile."""
        from .providers.home.access import opening_selection
        def valid():
            return current() and self.current(session)
        try:
            if not valid():
                raise QuerySuperseded()
            data=session.profile.home.data
            req=hc.Request(query,target)
            if query=="curtains":
                if target!="all" or not any(row["kind"]=="curtain" for row in data.get("openings",{}).values()):
                    raise ValueError("Unconfigured curtain aggregate")
            elif query not in ("windows","opening_doors","opening_other","opening_state","opening_position","opening_all") or not opening_selection(req,data):
                raise ValueError("Unconfigured opening query")
            async with asyncio.timeout(5):
                evaluation=await hp.evaluate(req,session.profile.home,reader)
            if not valid():
                raise QuerySuperseded()
            response=response_factory(language=language)
            response.async_set_speech(evaluation.speech)
            return ExecutionResult(response=response,presentation=evaluation.presentation)
        except QuerySuperseded:
            failure("native_superseded")
            return ExecutionResult(error="查询会话或设备绑定已更新，请重新发送。")
        except TimeoutError:
            failure("native_timeout")
            return ExecutionResult(error="内置查询超时。")
        except Exception:
            failure("native_exception")
            return ExecutionResult(error="内置查询暂时失败，请检查设备绑定及数据源。")

    async def execute(self,session,cap,reply,reader,response_factory,language,*,current):
        def valid():
            return current() and self.current(session)
        try:
            if not valid():
                raise QuerySuperseded()
            result=self.validate(session,cap,reply)
            if result.status=="hidden" or not result.readable:
                failure('native_unavailable')
                return ExecutionResult(error=coverage_note(result))
            p=session.profile
            presentation=None
            member_rendered=False
            async with asyncio.timeout(5):
                if cap["intent"]=="LuxeUtilityQuery":
                    req=uc.request_for(cap,reply,self.utility_contracts,session.now.date())
                    evaluation=await up.evaluate(req,p.utilities,reader,session.now,history_session=session.history,presentation=True)
                    text=evaluation.speech
                    presentation=evaluation.presentation
                elif cap["intent"]=="LuxeHomeQuery":
                    req=hc.request_for(cap,reply,self.home_contracts)
                    if self.presence_backend is not None and req.query in ("overview","family","family_count","person"):
                        refs={n:tuple(p.home.refs.get(e) for e in ids)
                              for n,ids in p.home.data["family"].items()}
                        members=await self.presence_backend.snapshot(reader,refs,session.now,p.revision)
                        if not valid():
                            raise QuerySuperseded()
                        member_rendered=True
                        if req.query=="overview":
                            evaluation=await hp.evaluate_overview(req,p.home,reader,p.appliances,
                                member_lines=hf.member_lines(members,session.now))
                            text=evaluation.speech
                        else:
                            text=hf.render_snapshot(req,members,session.now)
                    else:
                        evaluation=(await hp.evaluate_overview(req,p.home,reader,p.appliances)
                                    if req.query=="overview" else await hp.evaluate(req,p.home,reader))
                        text=evaluation.speech
                        presentation=evaluation.presentation
                elif cap["intent"] in ("LuxeLightQuery","LuxeApplianceQuery"):
                    light=cap["intent"]=="LuxeLightQuery"
                    provider=p.lights.provider if light else ApplianceProvider()
                    bindings=p.lights.bindings if light else p.appliances
                    req=light_request(cap,reply,p.lights,p.light_targets) if light else app_request(cap,reply)
                    ctx=ExecutionContext(bindings,reader,None,session.now,monotonic()+5,0,valid)
                    registry=CapabilityRegistry(0,await provider.async_capabilities(bindings))
                    spec=registry.resolve(req)
                    if spec is None:
                        raise ValueError("Unsupported provider request")
                    registry.validate_plan(QueryPlan((QueryStep("native",spec.id,spec.provider_id,req),)))
                    if light:
                        out=await provider.async_query(req,ctx)
                        if out.status!=QueryStatus.COMPLETED:
                            raise ValueError("Light unavailable")
                        text=light_render(out,p.lights.names.__getitem__)
                    else:
                        out=await provider.async_evaluate(req,ctx)
                        if out.result.status!=QueryStatus.COMPLETED:
                            raise ValueError("Appliance unavailable")
                        text=app_render(out)
                    ctx.checkpoint()
                else:
                    raise ValueError("Unknown provider")
            if not valid():
                raise QuerySuperseded()
            # The new overview explicitly reports each selected role's missing
            # data, partial light/environment scope and unconfigured members.
            # Retain generic coverage notices for all other capabilities.
            note="" if member_rendered or cap["id"]=="home.overview.overview_all" else coverage_note(result)
            response=response_factory(language=language)
            response.async_set_speech(text+("\n"+note if note else ""))
            return ExecutionResult(response=response,presentation=presentation)
        except QuerySuperseded:
            failure('native_superseded')
            return ExecutionResult(error="查询会话或设备绑定已更新，请重新发送。")
        except TimeoutError:
            failure('native_timeout')
            return ExecutionResult(error="内置查询超时。")
        except Exception:
            failure('native_exception')
            return ExecutionResult(error="内置查询暂时失败，请检查设备绑定及数据源。")
