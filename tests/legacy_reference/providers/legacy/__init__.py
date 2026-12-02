"""Explicit migration adapter for the validated legacy executor.

Legacy IDs retain their original parameter and routing semantics even when two
legacy IDs denote the same absolute date. This adapter is deliberately not
registered as a competing native CapabilitySpec provider.
"""
import asyncio
from datetime import date, timedelta
from dataclasses import dataclass

from ...business_model import BusinessRegistry
from ...query_planner import Step
from ...menu import PARAMETERS, parse_parameter
from ...intent_executor import execute_readonly
from ...core.targets import TargetRef, TargetKind
from ...core.periods import PeriodSpec, PeriodKind
from ...core.models import QueryRequest
from ...core.quality import QueryResult, QueryStatus, Limitation
from ...core.execution import QuerySuperseded


def legacy_target(key):
    f,t,m=key.family,key.target,key.metric
    if f=="utility":
        if t=="all":
            return TargetRef(TargetKind.PROPERTY,"legacy:all" if key.period=="all" else "legacy:"+key.account)
        return TargetRef(TargetKind.ACCOUNT,f"legacy:{t}:{key.account}")
    if f=="lights":
        kind=TargetKind.HOME if t=="all" else TargetKind.FIXTURE if t.startswith("lights.fixtures.") else TargetKind.AREA
    elif f=="appliance":
        kind=TargetKind.DEVICE_GROUP if t=="ac" else TargetKind.DEVICE
    elif f=="home":
        kind=(TargetKind.HOME if t=="all" else TargetKind.PERSON if m=="person"
              else TargetKind.DEVICE if m=="battery" else TargetKind.AREA)
    else:
        raise ValueError("Unsupported legacy family")
    return TargetRef(kind,"legacy:"+t)


def legacy_period(key,params,today):
    """Preserve absolute date meaning; never invent a date for latest readings."""
    p,m=key.period,key.metric
    if key.family=="appliance" and m in {"totalwater","totalenergy","cycles"}:
        return PeriodSpec(PeriodKind.LIFETIME)
    if key.family!="utility":
        return None
    if p in {"today","yesterday","before"}:
        return PeriodSpec.day(today-timedelta(days={"today":0,"yesterday":1,"before":2}[p]))
    if key.parameter:
        y=params.get("year",today.year-(p=="last_year"))
        if key.parameter in {"date","month_day"}:
            return PeriodSpec.day(date(y,params["month"],params["day"]))
        if key.parameter in {"month","year_month"}:
            return PeriodSpec.month(y,params["month"])
        if key.parameter=="year":
            return PeriodSpec.year(y)
        raise ValueError("Unsupported legacy parameter")
    if p in {"current","previous"}:
        d=today.replace(day=1)
        if p=="previous":
            d-=timedelta(days=1)
        return PeriodSpec.month(d.year,d.month)
    if p in {"year","last_year"}:
        return PeriodSpec.year(today.year-(p=="last_year"))
    if m in {"latest_usage","latest_cost","meter","settlement"}:
        # Requested latest billing metric, not a claim of actual bill freshness.
        return PeriodSpec(PeriodKind.LATEST_BILL)
    # Prior usage and last meter-read date do not establish an absolute period.
    if m in {"prior_usage","read"}:
        return None
    if m in {"year_usage","year_cost","year_pay","year_pay_count"}:
        return PeriodSpec.year(today.year)
    if p not in {"","all"}:
        raise ValueError("Unsupported legacy period")
    return None


@dataclass(frozen=True, slots=True)
class LegacyInvocation:
    step: Step
    request: QueryRequest
    reply: object


def prepare_legacy(menu,registry,step,today):
    """Validate exact legacy ID, semantic key, and parameter schema before dispatch."""
    if not isinstance(step,Step) or type(today) is not date:
        raise ValueError("Invalid legacy invocation")
    item=registry.by_id.get(step.capability)
    if item is None or item.key!=step.key:
        raise ValueError("Mismatched legacy capability")
    cap=menu.capabilities[step.capability]
    fields=PARAMETERS.get(cap.get("parameter"),())
    if (type(step.params) is not tuple or any(type(p) is not tuple or len(p)!=2 for p in step.params)):
        raise ValueError("Invalid legacy parameter tuple")
    params=dict(step.params)
    if (len(params)!=len(step.params) or set(params)!=set(fields)
            or set(params)!=set(cap.get("parameter_slots",{}))
            or any(type(v) is not int for v in params.values())):
        raise ValueError("Mismatched legacy parameters")
    if fields:
        expected=parse_parameter(cap["parameter"],"-".join(str(params[k]) for k in fields),
                  today,base_year=today.year+cap.get("parameter_year_offset",0))
        if expected!=params:
            raise ValueError("Invalid legacy date")
    request=QueryRequest(step.key.family,legacy_target(step.key),step.key.metric,
                         legacy_period(step.key,params,today))
    return LegacyInvocation(step,request,menu._query(step.capability,params))


def make_dispatch(*,hass,conversation_api,intent_api,handler_for,resolver,u,get_state,logger):
    """Reuse the old strict handler/slot validation without changing the Agent."""
    async def dispatch(cap,reply,context):
        return await execute_readonly(hass=hass,conversation_api=conversation_api,
            intent_api=intent_api,handler_for=handler_for,resolver=resolver,cap=cap,
            reply=reply,u=u,get_state=get_state,logger=logger,current=context.is_current)
    return dispatch


class LegacyProvider:
    provider_id="legacy"

    def __init__(self,menu,dispatch,visible=lambda cap:True):
        self.menu=menu
        self.registry=BusinessRegistry(menu.capabilities)
        self.dispatch=dispatch
        self.visible=visible

    def prepare(self,step,today):
        return prepare_legacy(self.menu,self.registry,step,today)

    async def async_query_step(self,step,context):
        invocation=self.prepare(step,context.now.date())
        request=invocation.request
        def limited(status,code,text=None):
            return QueryResult(request,status,limitations=(Limitation(code),),legacy_text=text)
        try:
            context.checkpoint()
            if not self.menu._available(step.capability,self.visible):
                return limited(QueryStatus.UNSUPPORTED,"legacy_capability_unavailable")
            async with asyncio.timeout(context.remaining_seconds()):
                result=await self.dispatch(self.menu.capabilities[step.capability],
                                           invocation.reply,context)
            context.checkpoint()
            if result.error is not None:
                return limited(QueryStatus.ERROR,"legacy_execution_error",result.error)
            data=result.response.as_dict()
            text=data.get("speech",{}).get("plain",{}).get("speech")
            if data.get("response_type")!="action_done" or not isinstance(text,str) or not text.strip():
                return limited(QueryStatus.ERROR,"legacy_invalid_response")
            return QueryResult(request,QueryStatus.COMPLETED,legacy_text=text)
        except QuerySuperseded:
            return limited(QueryStatus.CANCELLED,"superseded")
        except TimeoutError:
            return limited(QueryStatus.TIMEOUT,"deadline")
        except asyncio.CancelledError:
            raise
        except Exception:
            return limited(QueryStatus.ERROR,"legacy_execution_error")
