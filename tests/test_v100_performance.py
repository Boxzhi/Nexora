import asyncio
import unittest
import test_menu
from nexora_menu_test.performance import Performance,collect,phase,failure,measured,format_performance

class PerformanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_fixed_bounded_counts_and_exception_classification(self):
        now=[0]
        p=Performance(clock=lambda:now[0])
        with collect(p):
            with phase("request"):
                now[0]=1.25
            with self.assertRaises(TimeoutError):
                with phase("ai_delegate"):
                    now[0]+=2
                    raise TimeoutError("private account")
            with self.assertRaises(ValueError):
                with phase("recognition"):
                    raise ValueError("private entity")
            with self.assertRaises(asyncio.CancelledError):
                with phase("history_read"):
                    raise asyncio.CancelledError()
            failure("native_timeout")
            failure("secret arbitrary data")
            with phase("secret arbitrary data"):
                pass
        row=p.snapshot()["stages"]["request:completed"]
        self.assertEqual(row,{"count":1,"total_ms":1250,"max_ms":1250,"over_1000ms":1,"average_ms":1250.0})
        self.assertEqual(set(p.snapshot()["stages"]),{"request:completed","ai_delegate:timeout","recognition:error","history_read:cancelled"})
        self.assertEqual(p.snapshot()["failures"],{"native_timeout":1})
        self.assertNotIn("private",str(p.snapshot()))
        row["count"]=999
        self.assertEqual(p.snapshot()["stages"]["request:completed"]["count"],1)

    async def test_context_isolation_and_read_only_localized_report(self):
        a,b=Performance(),Performance()
        async def run(p,stage):
            with collect(p):
                await asyncio.sleep(0)
                self.assertEqual(measured(stage,lambda:42),42)
        await asyncio.gather(run(a,"recognition"),run(b,"profile"))
        with phase("request"):
            pass
        self.assertEqual(set(a.snapshot()["stages"]),{"recognition:completed"})
        self.assertEqual(set(b.snapshot()["stages"]),{"profile:completed"})
        self.assertIn("识别及匹配",format_performance(a.snapshot(),True))
        self.assertIn("Profile preparation",format_performance(b.snapshot(),False))
        self.assertEqual(format_performance(Performance().snapshot(),True),"暂无运行统计")

    def test_rc1_diagnostics_display_order_and_nonzero_failure_rows(self):
        from copy import deepcopy
        row={"count":2,"total_ms":400,"average_ms":200,"max_ms":250,"over_1000ms":0}
        error={"count":1,"total_ms":1200,"average_ms":1200,"max_ms":1200,"over_1000ms":1}
        zero={"count":0,"total_ms":0,"average_ms":0,"max_ms":0,"over_1000ms":0}
        snapshot={"stages":{"ai_delegate:completed":row,"request:error":error,
                            "native_execute:completed":row,"recognition:timeout":error,
                            "request:completed":row,"profile:completed":row,
                            "request:cancelled":zero,"arbitrary:completed":row},
                  "failures":{"history_error":2,"native_exception":0,"native_timeout":1,
                              "session_unavailable":0,"arbitrary":42}}
        before=deepcopy(snapshot)
        for zh,expected in (
            (True,("完整请求 · 完成","完整请求 · 异常","映射准备 · 完成","识别及匹配 · 超时",
                   "Native 执行 · 完成","AI 代理调用 · 完成","Native 超时：1","历史读取异常：2")),
            (False,("Request · completed","Request · error","Profile preparation · completed",
                    "Recognition · timeout","Native execution · completed","AI delegation · completed",
                    "Native timeout: 1","History error: 2")),
        ):
            report=format_performance(snapshot,zh)
            lines=report.splitlines()
            self.assertEqual(len(lines),len(expected))
            for line,prefix in zip(lines,expected):
                self.assertTrue(line.startswith(prefix),(line,prefix))
            self.assertIn("250 ms",report)
            self.assertIn("1200 ms",report)
            self.assertIn("≥1秒 0 次" if zh else "≥1 s: 0",report)
            self.assertNotIn("arbitrary",report)
        self.assertEqual(snapshot,before)
        empty={"stages":{"request:error":zero},"failures":{"native_timeout":0}}
        self.assertEqual(format_performance(empty,True),"暂无运行统计")
        self.assertEqual(format_performance(empty,False),"No runtime samples yet")
