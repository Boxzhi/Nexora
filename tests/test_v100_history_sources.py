"""Stage 8.7 source adapters, with temporary real databases."""
import asyncio
import hashlib
import sqlite3
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from types import SimpleNamespace as NS
from test_v100_utility_parity import NOW,Reader,SOURCE
from nexora_menu_test.providers.utilities import history_sources as s
from nexora_menu_test.providers.utilities import provider,history
from nexora_menu_test.providers.utilities.utility_templates import extract
from nexora_menu_test.providers.utilities.contract import Request

def db_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

class SGCCTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/"sgcc").mkdir()
        self.path=self.root/"sgcc"/"sgcc_usage.db"
        con=sqlite3.connect(self.path)
        try:
            for n in ("12345678","12349876"):
                con.execute(f"CREATE TABLE daily{n} (date TEXT,usage REAL)")
                con.execute(f"CREATE TABLE data{n} (name TEXT,value TEXT)")
                con.executemany(f"INSERT INTO daily{n} VALUES (?,?)",[
                    ("2026-11-29",0 if n.endswith("5678") else 9.5),("2026-11-28",1.5),
                    ("2026-11-28",2.5),("invalid",None)])
                con.executemany(f"INSERT INTO data{n} VALUES (?,?)",[
                    ("month_2026-11","28|19.95|other"),("month_2026-10","0|0|other"),
                    ("month_2026-09","bad"),("ignored_2026-11","1|2|3")])
            con.commit()
        finally:
            con.close()

    def test_read_only_exact_legacy_sql_and_account_separation(self):
        before=db_digest(self.path)
        got=s.read_sgcc(self.root,"5678")
        other=s.read_sgcc(self.root,"9876")
        con=sqlite3.connect(self.path)
        try:
            rows=con.execute("""SELECT 'daily',date,usage,NULL FROM
                (SELECT date,usage FROM daily12345678 ORDER BY date DESC LIMIT 730)
                UNION ALL SELECT 'monthly',substr(name,7),substr(value,1,instr(value,'|')-1),
                substr(substr(value,instr(value,'|')+1),1,instr(substr(value,instr(value,'|')+1),'|')-1)
                FROM (SELECT name,value FROM data12345678 WHERE name GLOB 'month_[0-9][0-9][0-9][0-9]-[0-9][0-9]'
                ORDER BY name DESC LIMIT 120)""").fetchall()
        finally:
            con.close()
        self.assertEqual([dict(x) for k in ("daily","monthly") for x in got[k]],
                         [dict(zip(("kind","period","usage","charge"),x)) for x in rows])
        self.assertNotEqual(got["daily"],other["daily"])
        self.assertEqual(db_digest(self.path),before)
        with self.assertRaises(TypeError):
            got["daily"][0]["usage"]=99

    def test_bounds_and_duplicates(self):
        con=sqlite3.connect(self.path)
        try:
            con.executemany("INSERT INTO daily12345678 VALUES (?,?)",[("2026-12-01",i) for i in range(800)])
            con.executemany("INSERT INTO data12345678 VALUES (?,?)",[("month_2026-12","1|2|3")]*140)
            con.commit()
        finally:
            con.close()
        got=s.read_sgcc(self.root,"5678")
        self.assertEqual((len(got["daily"]),len(got["monthly"])),(730,120))
        self.assertEqual(len(history.rows(got["daily"],"e",False,NOW.date(),False).get("2026-12-01",[])),0)

    def test_missing_ambiguous_mismatched_and_malicious_selectors(self):
        for selector in ("0000","5678' OR 1=1","../5678",""):
            with self.assertRaises(s.SourceError):
                s.read_sgcc(self.root,selector)
        con=sqlite3.connect(self.path)
        con.execute("CREATE TABLE daily99995678 (date TEXT,usage REAL)")
        con.commit()
        con.close()
        with self.assertRaises(s.SourceError):
            s.read_sgcc(self.root,"5678")
        con=sqlite3.connect(self.path)
        con.execute("DROP TABLE daily12345678")
        con.commit()
        con.close()
        with self.assertRaises(s.SourceError):
            s.read_sgcc(self.root,"5678")

    def test_missing_file_never_created_and_escape_rejected(self):
        self.path.unlink()
        with self.assertRaises(FileNotFoundError):
            s.read_sgcc(self.root,"5678")
        self.assertFalse(self.path.exists())
        with tempfile.TemporaryDirectory() as outside:
            other=Path(outside)/"other.db"
            other.touch()
            self.path.symlink_to(other)
            with self.assertRaises(s.SourceError):
                s.read_sgcc(self.root,"5678")

    def test_discovery_short_unique_suffixes_read_only(self):
        before=db_digest(self.path)
        self.assertEqual(s.discover_sgcc_selectors(self.root),("5678","9876"))
        self.assertEqual(db_digest(self.path),before)
        con=sqlite3.connect(self.path)
        con.execute("CREATE TABLE daily99995678 (date TEXT,usage REAL)")
        con.execute("CREATE TABLE data00001111 (name TEXT,value TEXT)")
        con.commit()
        con.close()
        before=db_digest(self.path)
        self.assertEqual(s.discover_sgcc_selectors(self.root),("45678","9876"))
        self.assertEqual(db_digest(self.path),before)
        for suffix in s.discover_sgcc_selectors(self.root):
            self.assertTrue(s.read_sgcc(self.root,suffix)["daily"])
        self.path.unlink()
        with self.assertRaises(FileNotFoundError):
            s.discover_sgcc_selectors(self.root)
        self.assertFalse(self.path.exists())

    def test_discovery_never_exposes_complete_or_long_identifier(self):
        con=sqlite3.connect(self.path)
        for n in ("1234","11111111123456789","22222222123456789"):
            con.execute(f"CREATE TABLE daily{n} (date TEXT,usage REAL)")
            con.execute(f"CREATE TABLE data{n} (name TEXT,value TEXT)")
        con.commit()
        con.close()
        self.assertEqual(s.discover_sgcc_selectors(self.root),("5678","9876"))

class GasTests(unittest.TestCase):
    def test_raw_state_month_utc_duplicates_and_limit(self):
        from sqlalchemy import create_engine,Column,Integer,Float,String
        from sqlalchemy.orm import declarative_base,Session
        Base=declarative_base()
        class Meta(Base):
            __tablename__="statistics_meta"
            id=Column(Integer,primary_key=True)
            statistic_id=Column(String)
        class Stat(Base):
            __tablename__="statistics"
            id=Column(Integer,primary_key=True)
            metadata_id=Column(Integer)
            start_ts=Column(Float)
            state=Column(Float)
            sum=Column(Float)
        engine=create_engine("sqlite://")
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add_all([Meta(id=1,statistic_id="crcgas:monthly_gas_usage"),
                             Meta(id=2,statistic_id="crcgas:monthly_bill_amount"),
                             Meta(id=3,statistic_id="not:gas")])
            t=datetime(2026,11,30,16,tzinfo=timezone.utc).timestamp()
            session.add_all([Stat(metadata_id=1,start_ts=t,state=0,sum=999),
                Stat(metadata_id=1,start_ts=t-1,state=5,sum=999),
                Stat(metadata_id=2,start_ts=t+1,state=12.5,sum=999),
                Stat(metadata_id=3,start_ts=t+2,state=1000,sum=1000)])
            session.commit()
            rows=s.select_gas(session,Stat,Meta)
            self.assertEqual([dict(x) for x in rows["usage"]],[{"kind":"usage","period":"2026-11","value":0.0},{"kind":"usage","period":"2026-11","value":5.0}])
            self.assertEqual(rows["charge"][0]["value"],12.5)
            self.assertEqual(len(history.rows(rows["usage"],"g",False,NOW.date(),True)["2026-11"]),2)
            session.add_all([Stat(metadata_id=1,start_ts=t+i+1000,state=i,sum=999) for i in range(250)])
            session.commit()
            rows=s.select_gas(session,Stat,Meta)
            self.assertEqual(len(rows["usage"])+len(rows["charge"]),240)
        engine.dispose()

class SessionTests(unittest.IsolatedAsyncioTestCase):
    def test_source_config_no_private_default_or_overlap(self):
        self.assertFalse(s.SourceConfig().configured("h.j"))
        for vals in ((("j","1234"),("l","001234")),(("j","1234"),("j","5678"))):
            with self.assertRaises(s.SourceError):
                s.SourceConfig(vals)

    async def test_request_scoped_reuse_failure_and_fresh_next_query(self):
        calls=[]
        async def sgcc(suffix):
            calls.append(suffix)
            if len(calls)>2:
                raise OSError("private path")
            return {"daily":[{"period":"2026-11-29","usage":0}],"monthly":[]}
        async def gas():
            return {"usage":[],"charge":[]}
        sources=s.HistorySources(s.SourceConfig((("j","1234"),("l","5678")),True),sgcc,gas,clock=lambda:NOW)
        session=sources.session()
        a,b=await asyncio.gather(session.async_read("h.j"),session.async_read("h.j"))
        self.assertIs(a,b)
        self.assertEqual(calls,["1234"])
        self.assertEqual(a.attr("h.j","daily")[0]["usage"],0)
        self.assertEqual((await session.async_read("h.l")).status,"ready")
        error=await sources.session().async_read("h.j")
        self.assertEqual(error.status,"error")
        self.assertIsNone(error.last_success)
        self.assertFalse(error.attributes)
        self.assertEqual(calls,["1234","5678","1234"])

    async def test_source_failure_no_fake_zero_and_legacy_path_unchanged(self):
        b=extract(SOURCE)
        reader=Reader()
        async def fail(_):
            raise OSError("private")
        async def gas():
            return {"usage":[],"charge":[]}
        configured=s.HistorySources(s.SourceConfig((("j","1234"),),True),fail,gas,clock=lambda:NOW)
        req=Request("e","h_day","j",year=2026,month=11,day=29)
        direct=await provider.evaluate(req,b,reader,NOW,history_session=configured.session())
        self.assertIn("历史数据源暂不可用",direct.speech)
        self.assertNotIn("0度",direct.speech)
        self.assertFalse(reader.calls)
        old=await provider.evaluate(req,b,reader,NOW)
        self.assertIn("历史数据缓存尚未就绪",old.speech)
        self.assertEqual(len(reader.calls),1)

    async def test_direct_reply_parity_zero_and_water_existing_path(self):
        b=extract(SOURCE)
        reader=Reader()
        async def sgcc(_):
            return {"daily":[{"period":"2026-11-29","usage":0}],"monthly":[]}
        async def gas():
            return {"usage":[],"charge":[]}
        configured=s.HistorySources(s.SourceConfig((("j","1234"),),True),sgcc,gas,clock=lambda:NOW)
        req=Request("e","h_day","j",year=2026,month=11,day=29)
        direct=await provider.evaluate(req,b,reader,NOW,history_session=configured.session())
        self.assertIn("0度",direct.speech)
        reader.values[b.refs["h.j"].entity_id]=("ready",{"last_success":NOW.isoformat(),"daily":[{"period":"2026-11-29","usage":0}],"monthly":[]})
        old=await provider.evaluate(req,b,reader,NOW)
        self.assertEqual(direct.speech,old.speech)
        reader.values[b.refs["w.bill"].entity_id]=("ready",{"recent_bills":[{"CBNY":"202611","FBYSL":0,"ZJJE":0}]})
        w=Request("w","h_month_usage","j",year=2026,month=11)
        direct=await provider.evaluate(w,b,reader,NOW,history_session=configured.session())
        old=await provider.evaluate(w,b,reader,NOW)
        self.assertEqual(direct.speech,old.speech)
        self.assertIn("0吨",direct.speech)

    async def test_cancelled_request_does_not_start_overlapping_read(self):
        started=asyncio.Event()
        finish=asyncio.Event()
        calls=[]
        async def sgcc(suffix):
            calls.append(suffix)
            started.set()
            await finish.wait()
            return {"daily":[],"monthly":[]}
        async def gas():
            return {"usage":[],"charge":[]}
        sources=s.HistorySources(s.SourceConfig((("j","1234"),),True),sgcc,gas,clock=lambda:NOW)
        first=asyncio.create_task(sources.session().async_read("h.j"))
        await started.wait()
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await first
        second=asyncio.create_task(sources.session().async_read("h.j"))
        await asyncio.sleep(0)
        self.assertEqual(calls,["1234"])
        finish.set()
        self.assertEqual((await second).status,"ready")
        self.assertEqual(calls,["1234","1234"])

    async def test_alpha7_latest_sgcc_bill_uses_formal_period_not_reset(self):
        b=extract(SOURCE)
        reader=Reader()
        calls=[]
        async def sgcc(suffix):
            calls.append(suffix)
            return {"daily":[], "monthly":[
                {"period":"2026-10","usage":210 if suffix=="1234" else 12,"charge":121.2 if suffix=="1234" else 7.2},
                {"period":"2026-09","usage":99,"charge":55},
                {"period":"2026-12","usage":999,"charge":999}]}
        async def gas():
            raise AssertionError("gas not requested")
        configured=s.HistorySources(s.SourceConfig((("j","1234"),("l","5678"))),sgcc,gas,clock=lambda:NOW)
        session=configured.session()
        for prop,usage,cost in (("j","210度","121.20元"),("l","12度","7.20元")):
            for metric,expected in (("latest_usage",usage),("latest_cost",cost)):
                req=Request("e",metric,prop)
                reader.values[b.refs["e."+prop+"."+metric].entity_id]=("888",{"last_reset":"2026-11"})
                direct=await provider.evaluate(req,b,reader,NOW,history_session=session)
                self.assertIn(expected,direct.speech)
                self.assertIn("账单月份：2026-10",direct.speech)
                self.assertNotIn("888",direct.speech)
        self.assertEqual(calls,["1234","5678"])
        self.assertFalse(reader.calls)
        old=await provider.evaluate(Request("e","latest_cost","j"),b,reader,NOW)
        self.assertIn("888.00元",old.speech)
        self.assertIn("2026-11",old.speech)

    async def test_alpha7_latest_bill_does_not_substitute_older_values(self):
        b=extract(SOURCE)
        reader=Reader()
        cases=[
            ([{"period":"2026-10","usage":0,"charge":0}],"0.00元","2026-10"),
            ([{"period":"2026-10","charge":"unknown"},{"period":"2026-09","charge":55}],"数据不可用","2026-10"),
            ([{"period":"2026-10","charge":2},{"period":"2026-10","charge":3}],"重复记录","2026-10"),
            ([],"暂无有效月度账单",""),
        ]
        for records,expected,period in cases:
            async def sgcc(_):
                return {"daily":[],"monthly":records}
            async def gas():
                raise AssertionError("gas not requested")
            configured=s.HistorySources(s.SourceConfig((("j","1234"),)),sgcc,gas,clock=lambda:NOW)
            direct=await provider.evaluate(Request("e","latest_cost","j"),b,reader,NOW,history_session=configured.session())
            self.assertIn(expected,direct.speech)
            if period:
                self.assertIn(period,direct.speech)
            self.assertNotIn("55.00元",direct.speech)
        async def fail(_):
            raise OSError("private")
        configured=s.HistorySources(s.SourceConfig((("j","1234"),)),fail,gas,clock=lambda:NOW)
        direct=await provider.evaluate(Request("e","latest_cost","j"),b,reader,NOW,history_session=configured.session())
        self.assertIn("历史数据源暂不可用",direct.speech)
        direct=await provider.evaluate(Request("e","latest_cost","l"),b,reader,NOW,history_session=configured.session())
        self.assertIn("历史数据源尚未配置",direct.speech)
        self.assertFalse(reader.calls)
