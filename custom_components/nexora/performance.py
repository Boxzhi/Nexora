"""Bounded process-local timing; no request text, identity or raw errors."""
from contextvars import ContextVar
from contextlib import contextmanager
from time import monotonic
import asyncio

STAGES=("request","profile","registry_scan","binding_projection","recognizer_index",
        "availability","recognition","native_execute","history_read","ai_delegate")
FAILURES=("session_unavailable","native_unavailable","native_superseded",
          "native_timeout","native_exception","history_error")
OUTCOMES=("completed","error","timeout","cancelled")
_active=ContextVar("nexora_performance",default=None)

class Performance:
    def __init__(self,clock=monotonic):
        self.clock=clock
        self.rows={}
        self.failures={}
    def record(self,stage,outcome,started):
        if stage not in STAGES or outcome not in OUTCOMES:
            return
        elapsed=max(0,round((self.clock()-started)*1000))
        row=self.rows.setdefault(stage+":"+outcome,{"count":0,"total_ms":0,"max_ms":0,"over_1000ms":0})
        row["count"]+=1
        row["total_ms"]+=elapsed
        row["max_ms"]=max(row["max_ms"],elapsed)
        row["over_1000ms"]+=int(elapsed>=1000)
    def fail(self,kind):
        if kind in FAILURES:
            self.failures[kind]=self.failures.get(kind,0)+1
    def snapshot(self):
        return {"schema":1,"scope":"in_memory_since_agent_setup",
                "stages":{k:{**v,"average_ms":round(v["total_ms"]/v["count"],1)} for k,v in self.rows.items()},
                "failures":dict(self.failures)}

@contextmanager
def collect(performance):
    token=_active.set(performance)
    try:
        yield
    finally:
        _active.reset(token)

@contextmanager
def phase(stage):
    collector=_active.get()
    if collector is None:
        yield
        return
    start=collector.clock()
    outcome="completed"
    try:
        yield
    except asyncio.CancelledError:
        outcome="cancelled"
        raise
    except TimeoutError:
        outcome="timeout"
        raise
    except Exception:
        outcome="error"
        raise
    finally:
        collector.record(stage,outcome,start)

def measured(stage,fn,*args,**kwargs):
    with phase(stage):
        return fn(*args,**kwargs)

def failure(kind):
    collector=_active.get()
    if collector is not None:
        collector.fail(kind)

def format_performance(snapshot,zh):
    names=dict(zip(STAGES,("完整请求","映射准备","注册表扫描","绑定映射解析","识别索引构建",
        "能力可用性评估","识别及匹配","Native 执行","历史数据读取","AI 代理调用"))) if zh else dict(zip(STAGES,
        ("Request","Profile preparation","Registry scan","Binding projection","Recognizer index",
         "Availability","Recognition","Native execution","History read","AI delegation")))
    errors=dict(zip(FAILURES,("查询环境不可用","能力不可用","会话或绑定已更新","Native 超时","Native 执行异常","历史读取异常"))) if zh else dict(zip(FAILURES,
        ("Session unavailable","Capability unavailable","Superseded","Native timeout","Native exception","History error")))
    outcomes=dict(zip(OUTCOMES,("完成","异常","超时","取消"))) if zh else dict(zip(OUTCOMES,OUTCOMES))
    # Collection order depends on when nested phases finish. Render the
    # declared diagnostic order instead, with the complete request first.
    # Zero-sample rows are not observations and need not occupy the form.
    lines=[]
    stages=snapshot.get("stages",{})
    for stage in STAGES:
        for status in OUTCOMES:
            row=stages.get(stage+":"+status)
            if not row or row["count"]<=0:
                continue
            lines.append(f"{names[stage]} · {outcomes[status]}：{row['count']} 次，平均 {row['average_ms']} ms，最大 {row['max_ms']} ms，≥1秒 {row['over_1000ms']} 次" if zh else
                f"{names[stage]} · {outcomes[status]}: {row['count']} calls, mean {row['average_ms']} ms, max {row['max_ms']} ms, ≥1 s: {row['over_1000ms']}")
    failures=snapshot.get("failures",{})
    for kind in FAILURES:
        count=failures.get(kind,0)
        if count>0:
            lines.append(f"{errors[kind]}：{count}" if zh else f"{errors[kind]}: {count}")
    return "\n".join(lines) or ("暂无运行统计" if zh else "No runtime samples yet")
