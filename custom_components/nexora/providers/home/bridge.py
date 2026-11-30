"""Opt-in Home bridge. Never execute a legacy intent or fallback after native failure."""
import asyncio
import logging
from ...executor import ExecutionResult
from ...data_access.ha_reader import HAEntityReader
from .contract import registry,request_for
from .bindings import build
from .provider import evaluate

_LOGGER=logging.getLogger(__name__)

class NativeHomeBridge:
    def __init__(self,reader_factory=HAEntityReader.from_hass,*,contracts=None):
        self.reader_factory=reader_factory
        self.registry=contracts if contracts is not None else registry()
        self._source=None
        self._bindings=None

    def owns(self,cid):
        return cid in self.registry

    async def async_execute(self,hass,resolver,cap,reply,language,response_factory,*,current):
        phase="contract"
        try:
            if not current():
                return ExecutionResult(error="查询会话已更新。")
            request=request_for(cap,reply,self.registry)
            source=resolver.extractor.data.get("LuxeHomeQuery")
            if source is None:
                return ExecutionResult(error="内置全屋状态映射不可用，请保留原有全屋意图库或关闭内置全屋状态模式。")
            phase="binding"
            reader=self.reader_factory(hass)
            if source is not self._source:
                self._bindings=build(source,reader)
                self._source=source
            bindings=self._bindings
            phase="read_evaluate"
            async with asyncio.timeout(5):
                result=await evaluate(request,bindings,reader)
            if not current():
                return ExecutionResult(error="查询会话已更新。")
            if resolver.extractor.data.get("LuxeHomeQuery") is not source:
                return ExecutionResult(error="内置全屋状态映射已更新，请重新发送。")
            phase="response"
            response=response_factory(language=language)
            response.async_set_speech(result.speech)
            return ExecutionResult(response=response)
        except TimeoutError:
            return ExecutionResult(error="内置全屋状态查询超时。")
        except Exception as err:
            _LOGGER.warning("Native home failure: phase=%s type=%s",phase,type(err).__name__)
            return ExecutionResult(error="内置全屋状态查询暂时失败，请检查映射及数据源。")
