"""Final member rendering; historical recovery keeps the same concise format as live states."""
import unittest
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
import test_menu
from nexora_menu_test.providers.home import family as f
from nexora_menu_test.providers.home.presence_backend import MemberPresence
from nexora_menu_test.providers.home.presence_history import Presence,GAP
from nexora_menu_test.reply_format import polish_native_reply

NOW=datetime(2026,12,3,17,23,tzinfo=timezone(timedelta(hours=8)))
def at(y,m,d,h,minute):
    return datetime(y,m,d,h,minute,tzinfo=NOW.tzinfo).timestamp()
def req(q,t="all"):
    return SimpleNamespace(query=q,target=t)
def member(state,stamp=None,stale=False):
    return MemberPresence(True,Presence(state,stamp,now_ts(),stale))
def now_ts():
    return NOW.timestamp()

class MemberRenderTests(unittest.TestCase):
    def setUp(self):
        self.values={"奶奶":member("home",at(2026,12,3,16,16)),
                     "爸爸":member("not_home",at(2026,11,23,17,47)),
                     "妈妈":member("not_home",at(2026,12,3,9,59),True),
                     "爷爷":MemberPresence(False,Presence(GAP))}
        self.lines=["爸爸：未连接（11-23 17:47）","妈妈：未连接（今日 09:59）","爷爷：未配置",
                    "奶奶：已连接（今日 16:16）"]
    def test_fixed_order_without_history_note(self):
        self.assertEqual(f.member_lines(self.values,NOW),self.lines)
        got=f.render_snapshot(req("family"),self.values,NOW)
        self.assertEqual(got,"家庭成员（Wi-Fi）\n\n"+"\n".join(self.lines))
        self.assertEqual(polish_native_reply(got,{"home.family.family_all"}),got)
        self.assertTrue(self.values["妈妈"].presence.stale)
        self.assertNotIn("部分状态来自历史记录",got)
    def test_no_note_when_only_live_and_no_invented_time(self):
        self.values["妈妈"]=member("not_home")
        self.values["奶奶"]=member(GAP)
        self.assertEqual(f.member_lines(self.values,NOW),["爸爸：未连接（11-23 17:47）",
                         "妈妈：未连接","爷爷：未配置","奶奶：状态未知"])
    def test_local_calendar_format(self):
        for stamp,expected in ((at(2026,12,3,12,1),"今日 12:01"),(at(2026,12,2,8,5),"昨日 08:05"),
                               (at(2026,11,30,1,2),"11-30 01:02"),(at(2025,12,31,23,59),"2025-12-31 23:59"),
                               (None,""),(at(2026,12,4,1,1),"")):
            with self.subTest(stamp=stamp):
                self.assertEqual(f.transition_time(stamp,NOW),expected)
    def test_person_and_count(self):
        self.assertEqual(f.render_snapshot(req("person","妈妈"),self.values,NOW),
                         "妈妈：未连接家庭 Wi-Fi（今日 09:59）")
        self.assertEqual(f.render_snapshot(req("person","爷爷"),self.values,NOW),"爷爷：未配置")
        count=f.render_snapshot(req("family_count"),self.values,NOW)
        self.assertEqual(count,"家庭 Wi-Fi 连接人数\n\n已连接：1人\n未连接：2人\n未配置：1人")
        self.assertEqual(polish_native_reply(count,{"home.family.family_count_all"}),count)
