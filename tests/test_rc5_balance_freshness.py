"""RC.5: prefer SGCC account-level successful collection time on every route."""
import unittest
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from test_v100_utility_parity import Reader,SOURCE,extract,profile
from nexora_menu_test.providers.utilities.provider import evaluate
from nexora_menu_test.providers.utilities.contract import Request
from nexora_menu_test.providers.utilities.readings import Readings,balance_stamp

NOW=datetime(2026,12,4,11,tzinfo=timezone(timedelta(hours=8)))
OLD="2026-12-03, 07:05:29"
FETCH="2026-12-04T00:05:01+00:00"

class BalanceFreshness(unittest.IsolatedAsyncioTestCase):
    async def test_all_electric_timestamp_routes(self):
        reader=Reader()
        b=extract(SOURCE,reader)
        profile(reader,b,NOW,"normal")
        for p,amount in (("j","65.02"),("l","82.60")):
            reader.values[b.refs["e."+p+".balance"].entity_id]=(amount,{"last_reset":OLD,"last_fetched_at":FETCH if p=="l" else "2026-12-04T07:03:00+08:00"})
        for p,expected in (("j","2026-12-04 07:03:00"),("l","2026-12-04 08:05:01")):
            out=await evaluate(Request("e","balance",p,""),b,reader,NOW,presentation=True)
            self.assertEqual(out.presentation["balance_update"],expected)
            out=await evaluate(Request("e","update",p,""),b,reader,NOW)
            self.assertIn(expected,out.speech)
        out=await evaluate(Request("all","updates","j","all"),b,reader,NOW)
        self.assertIn("2026-12-04 07:03:00",out.speech)
        self.assertIn("2026-12-04 08:05:01",out.speech)
        self.assertNotIn("2026-12-03 07:05:29",out.speech)

    def test_legacy_missing_invalid_and_unavailable(self):
        for raw in (None,"unknown","malformed","2026-12-04T08:00:00","2027-01-01T00:00:00+08:00"):
            with self.subTest(raw=raw):
                r=Readings({"b":SimpleNamespace(state="82.6",attributes={"last_reset":OLD,"last_fetched_at":raw})})
                self.assertEqual(balance_stamp(r,"b",NOW),"2026-12-03 07:05:29")
        r=Readings({"b":SimpleNamespace(state="unavailable",attributes={"last_reset":OLD,"last_fetched_at":FETCH})})
        self.assertEqual(balance_stamp(r,"b",NOW),"数据不可用")
        self.assertEqual(balance_stamp(Readings({}),"b",NOW),"数据不可用")
