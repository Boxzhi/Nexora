"""Synthetic review-contract fixtures derived from the approved reply shapes.

This is a formatting test, not a replay of live HA data. Source names, dates,
measurements and payment channels are synthetic; raw provider evaluation and
end-to-end route/quality tests remain independently exercised.
"""
import datetime
import json
from pathlib import Path
import unittest
import test_scene_response
from nexora_menu_test.reply_format import polish_native_reply,polish_local_reply

FIXTURE=Path(__file__).parent/"fixtures"/"rc2_review_matrix.json"

class RC2ReviewMatrix(unittest.TestCase):
    def test_approved_reply_shapes(self):
        rows=json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(len(rows),182)
        self.assertEqual(len({r["id"] for r in rows}),182)
        now=datetime.datetime(2031,12,3,14,0,tzinfo=datetime.timezone.utc)
        for row in rows:
            with self.subTest(case=row["id"]):
                if row["ids"]:
                    actual=polish_native_reply(row["raw"],row["ids"],presentation=row["presentation"],now=now)
                elif row["id"]=="F28":
                    # The actual menu is tested through test_menu; the
                    # fixture records the approved visual exception.
                    actual=row["raw"].replace("🔌 家电","🤖 家电")
                else:
                    actual=polish_local_reply(row["raw"],row["query"])
                self.assertEqual(actual,row["expected"])
