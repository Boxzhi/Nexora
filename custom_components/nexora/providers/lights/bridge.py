"""Opt-in compatibility bridge for the existing registered light catalog.

Uses the already fingerprint-verified local mapping, never executes its template.
No fallback to the legacy handler for an owned native query after a failure.
"""
import asyncio
from dataclasses import dataclass
from datetime import datetime,timezone
from time import monotonic

from ...core.bindings import (BindingSnapshot,DeviceBinding,RoleBinding,
    BindingOrigin,BindingDisposition)
from ...core.targets import TargetRef,TargetKind
from ...core.models import QueryRequest,QueryStep,QueryPlan
from ...core.registry import CapabilityRegistry
from ...core.execution import ExecutionContext,QuerySuperseded
from ...core.quality import QueryStatus
from ...data_access.ha_reader import HAEntityReader
from ...executor import ExecutionResult
from ...diagnostic_ids import BUILTIN_IDS
from ...plan_executor import LIGHT_NAMES
from . import LightsProvider,Scope,FIXTURE_METRICS,SCOPE_METRICS
from .render import render

from .contract import OWNED,Profile,source_key,build_profile,request_for

class NativeLightsBridge:
    def __init__(self,reader_factory=HAEntityReader.from_hass):
        self.reader_factory=reader_factory
        self._key=None
        self._profile=None

    def owns(self,cid):
        return cid in OWNED

    def profile(self,data,reader):
        key=source_key(data)
        if key!=self._key:
            profile=build_profile(key,reader)
            self._key,self._profile=key,profile
        return self._profile

    async def async_execute(self,hass,resolver,cap,reply,language,response_factory,*,current):
        try:
            if not current():
                raise QuerySuperseded()
            # This is local read-only metadata and state access, not native
            # Intent execution. The existing visibility/route checks still apply.
            data=resolver.extractor.data.get("LuxeLightQuery")
            if data is None:
                return ExecutionResult(error="内置灯光映射不可用，请保留原有灯光意图库或关闭内置灯光模式。")
            reader=self.reader_factory(hass)
            profile=self.profile(data,reader)
            request=request_for(cap,reply,profile,resolver.targets)
            context=ExecutionContext(profile.bindings,reader,None,datetime.now(timezone.utc),
                monotonic()+5,0,current)
            async with asyncio.timeout(5):
                specs=await profile.provider.async_capabilities(profile.bindings)
                registry=CapabilityRegistry(0,specs)
                spec=registry.resolve(request)
                if spec is None:
                    raise ValueError("Unregistered native light metric")
                registry.validate_plan(QueryPlan((QueryStep("native",spec.id,spec.provider_id,request),)))
                result=await profile.provider.async_query(request,context)
                context.checkpoint()
            if result.status!=QueryStatus.COMPLETED:
                return ExecutionResult(error="内置灯光查询不可用，请检查设备绑定。")
            response=response_factory(language=language)
            response.async_set_speech(render(result,profile.names.__getitem__))
            return ExecutionResult(response=response)
        except QuerySuperseded:
            return ExecutionResult(error="查询会话已更新。")
        except TimeoutError:
            return ExecutionResult(error="内置灯光查询超时。")
        except Exception:
            return ExecutionResult(error="内置灯光查询暂时失败，请检查映射及设备绑定。")
