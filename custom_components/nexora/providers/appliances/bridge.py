"""Opt-in adapter from exact registered appliance capabilities to native execution."""
import asyncio
from datetime import datetime,timezone
from time import monotonic
from ...core.models import QueryRequest,QueryPlan,QueryStep
from ...core.registry import CapabilityRegistry
from ...core.execution import ExecutionContext,QuerySuperseded
from ...core.quality import QueryStatus
from ...data_access.ha_reader import HAEntityReader
from ...executor import ExecutionResult
from .contract import CAPABILITIES
from .provider import ApplianceProvider,TARGETS,source_key,build_bindings,period_for,render

def request_for(cap,reply):
    cid=cap.get("id")
    pair=CAPABILITIES.get(cid)
    if pair is None:
        raise ValueError("Unregistered appliance capability")
    device,metric=pair
    slots={"luxe_appliance_device":device,"luxe_appliance_query":metric}
    if (cap.get("intent")!="LuxeApplianceQuery" or cap.get("read_only") is not True
            or cap.get("parameter") or cap.get("parameter_slots") or cap.get("native_slots")
            or cap.get("slots")!=slots or reply.capability!=cid or reply.slots!=slots
            or reply.sentence!=cap.get("sentence")):
        raise ValueError("Mismatched appliance capability")
    return QueryRequest("appliance",TARGETS[device],metric,period_for(device,metric))

class NativeApplianceBridge:
    def __init__(self,reader_factory=HAEntityReader.from_hass):
        self.reader_factory=reader_factory
        self.provider=ApplianceProvider()
        self._key=None
        self._bindings=None

    def owns(self,cid):
        return cid in CAPABILITIES

    def profile(self,data,reader):
        key=source_key(data)
        if key!=self._key:
            bindings=build_bindings(key,reader)
            self._key,self._bindings=key,bindings
        return self._bindings

    async def async_execute(self,hass,resolver,cap,reply,language,response_factory,*,current):
        try:
            if not current():
                raise QuerySuperseded()
            request=request_for(cap,reply)
            data=resolver.extractor.data.get("LuxeApplianceQuery")
            if data is None:
                return ExecutionResult(error="内置家电映射不可用，请保留原有家电意图库或关闭内置家电模式。")
            reader=self.reader_factory(hass)
            bindings=self.profile(data,reader)
            context=ExecutionContext(bindings,reader,None,datetime.now(timezone.utc),monotonic()+5,0,current)
            async with asyncio.timeout(5):
                registry=CapabilityRegistry(0,await self.provider.async_capabilities(bindings))
                spec=registry.resolve(request)
                if spec is None:
                    return ExecutionResult(error="内置家电查询不可用，请检查设备绑定。")
                registry.validate_plan(QueryPlan((QueryStep("native",spec.id,spec.provider_id,request),)))
                result=await self.provider.async_evaluate(request,context)
                context.checkpoint()
            if result.result.status!=QueryStatus.COMPLETED:
                return ExecutionResult(error="内置家电查询不可用，请检查设备绑定。")
            response=response_factory(language=language)
            response.async_set_speech(render(result))
            return ExecutionResult(response=response)
        except QuerySuperseded:
            return ExecutionResult(error="查询会话已更新。")
        except TimeoutError:
            return ExecutionResult(error="内置家电查询超时。")
        except Exception:
            return ExecutionResult(error="内置家电查询暂时失败，请检查映射及设备绑定。")
