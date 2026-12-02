"""Opt-in native utility bridge, with no legacy execution on native failure."""
import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo
from ...executor import ExecutionResult
from ...data_access.ha_reader import HAEntityReader
from .utility_templates import bind_profile
from .contract import registry,request_for
from .provider import evaluate

_LOGGER=logging.getLogger(__name__)

class NativeUtilityBridge:
    def __init__(self,reader_factory=HAEntityReader.from_hass,clock=None,*,contracts=None):
        self.reader_factory=reader_factory
        self.clock=clock or (lambda hass:datetime.now(ZoneInfo(hass.config.time_zone)))
        self.registry=contracts if contracts is not None else registry()
        self._profile=None
        self._bindings=None

    def owns(self,cid):
        return cid in self.registry

    async def async_execute(self,hass,resolver,cap,reply,language,response_factory,*,current):
        phase="contract"
        try:
            if not current():
                return ExecutionResult(error="查询会话已更新。")
            now=self.clock(hass)
            request=request_for(cap,reply,self.registry,now.date())
            profile=resolver.extractor.data.get("LuxeUtilityQuery")
            if profile is None:
                return ExecutionResult(error="内置水电气映射不可用，请保留原有意图库或关闭内置水电气模式。")
            phase="binding"
            reader=self.reader_factory(hass)
            if profile is not self._profile:
                self._bindings=bind_profile(profile,reader)
                self._profile=profile
            phase="read_evaluate"
            async with asyncio.timeout(5):
                result=await evaluate(request,self._bindings,reader,now)
            if not current():
                return ExecutionResult(error="查询会话已更新。")
            if resolver.extractor.data.get("LuxeUtilityQuery") is not profile:
                return ExecutionResult(error="内置水电气映射已更新，请重新发送。")
            phase="response"
            response=response_factory(language=language)
            response.async_set_speech(result.speech)
            return ExecutionResult(response=response)
        except TimeoutError:
            return ExecutionResult(error="内置水电气查询超时。")
        except Exception as err:
            # No entity IDs, values or raw exception text in logs.
            _LOGGER.warning("Native utility failure: phase=%s type=%s",phase,type(err).__name__)
            return ExecutionResult(error="内置水电气查询暂时失败，请检查映射及数据源。")
