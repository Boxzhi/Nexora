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
