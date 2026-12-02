"""Test the native computation against the fingerprint-verified, anonymized template."""
import base64
import gzip
import unittest
from datetime import datetime,timedelta,timezone,date
from pathlib import Path
from types import SimpleNamespace
from math import isfinite
from jinja2 import Environment
import test_menu
from nexora_menu_test.providers.utilities.contract import registry,request_for
from nexora_menu_test.providers.utilities.utility_templates import extract
from nexora_menu_test.providers.utilities.provider import evaluate
from nexora_menu_test.core.bindings import EntityRef
from nexora_menu_test.data_access.entity_reader import EntitySnapshot

SOURCE=gzip.decompress(base64.b64decode((Path(__file__).parent/"fixtures/v100_legacy_utility_body.jinja.gz.b64").read_text())).decode()
TZ=timezone(timedelta(hours=8))
NOW=datetime(2026,11,30,17,0,tzinfo=TZ)

def as_datetime(v,default=None):
    if isinstance(v,datetime):
        return v
    try:
        return datetime.fromisoformat(str(v))
    except (ValueError,TypeError):
        return default

def as_timestamp(v):
    d=as_datetime(v)
    return (d if d.tzinfo else d.replace(tzinfo=TZ)).timestamp()

def is_number(v):
    try:
        return not isinstance(v,bool) and isfinite(float(v))
    except (TypeError,ValueError,OverflowError):
        return False

class Reader:
    def __init__(self):
        self.values={}
        self.calls=[]
    def reference(self,eid):
        return EntityRef(eid,"reg:"+eid)
    def state(self,eid):
        return self.values.get(eid,("unknown",{}))[0]
    def attr(self,eid,key):
        return self.values.get(eid,("unknown",{}))[1].get(key)
    async def async_read_selected(self,refs,attrs):
        self.calls.append(refs)
        return tuple(EntitySnapshot(r,self.state(r.entity_id),{k:v for k,v in self.values.get(r.entity_id,("unknown",{}))[1].items() if k in attrs}) for r in refs)

def slots_for(cap,now):
    params={"year":now.year,"month":now.month,"day":min(28,now.day)}
    return cap["slots"]|{v:params[k] for k,v in cap.get("parameter_slots",{}).items()}

def profile(reader,b,now,mode):
    reader.values.clear()
    def put(role,v,**attrs):
        reader.values[b.refs[role].entity_id]=(str(v),attrs)
    for i,(role,ref) in enumerate(b.refs.items()):
        put(role,"unknown" if mode=="missing" else (0 if mode=="zero" else round(1.25+i*1.1,3)))
    if mode=="missing":
        return
    for p,amount in (("j","24.99"),("l","50.00")):
        for metric in b.electric:
            put("e."+p+"."+metric,amount if metric=="balance" else 0 if mode=="zero" else 123.456,
                last_reset=now.isoformat())
    put("g.balance","-8.50" if mode=="negative" else "70.60")
    put("g.debt","8.50" if mode=="negative" else 0)
    put("g.fresh","stale" if mode=="stale" else "fresh")
    put("g.status","正常")
    put("g.payfresh","stale" if mode=="stale" else "fresh")
    put("g.tier1_remaining",0 if mode=="zero" else 50)
    put("g.tier2_remaining",240)
    put("g.bill_month",now.strftime("%Y-%m"))
    put("g.prior_read",now.date().isoformat())
    put("g.update",now.isoformat())
    put("g.payment_update",now.isoformat())
    put("g.last_pay_date",now.isoformat())
    put("g.last_pay_channel","测试渠道")
    put("g.settlement","已结算")
    put("g.read",now.date().isoformat())
    current=now.strftime("%Y-%m")
    previous=(now.replace(day=1)-timedelta(days=1)).strftime("%Y-%m")
    mrows=[{"period":previous,"usage":"15.25","charge":"33.12"},
           {"period":current,"usage":"0" if mode=="zero" else "11.11","charge":"0" if mode=="zero" else "12.34"},
           {"period":"2025-01","usage":"14","charge":"32"}]
    drows=[{"period":now.date().isoformat(),"usage":"0" if mode=="zero" else "3.125"},
           {"period":now.date().replace(day=1).isoformat(),"usage":"2.1"},
           {"period":(now.date()-timedelta(days=1)).isoformat(),"usage":"1.2"}]
    if mode=="duplicate":
        mrows.append(dict(mrows[1]))
        drows.append(dict(drows[0]))
    elif mode=="invalid":
        mrows[1]["usage"]="unknown"
        drows[0]["usage"]="-1"
    elif mode=="unbilled":
        mrows=mrows[:1]+mrows[2:]
    timestamp=(now-timedelta(hours=3) if mode=="stale" else now).isoformat()
    for p in ("j","l"):
        put("h."+p,"stale" if mode=="stale" else "ready",last_success=timestamp,daily=drows,monthly=mrows)
    put("h.g","ready",last_success=timestamp,
        usage=[{"period":x["period"],"value":x["usage"]} for x in mrows],
        charge=[{"period":x["period"],"value":x["charge"]} for x in mrows])
    put("w.balance","93.92",arrears="7.2" if mode=="negative" else "0",last_successful_fetch=now.isoformat())
    put("w.bill","ready",usage="8",charge="20",read_date=now.date().isoformat(),end_meter="10",billing_month=current,last_successful_fetch=now.isoformat(),
        recent_bills=[{"CBNY":x["period"].replace("-",""),"FBYSL":x["usage"],"ZJJE":x["charge"]} for x in mrows])

class UtilityParity(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.reader=Reader()
        self.bindings=extract(SOURCE,self.reader)
        self.registry=registry()
        self.template=Environment().from_string(SOURCE)
    async def check_all(self,now,mode):
        profile(self.reader,self.bindings,now,mode)
        globals=dict(states=self.reader.state,state_attr=self.reader.attr,is_state=lambda e,v:self.reader.state(e)==v,
            now=lambda:now,timedelta=timedelta,as_datetime=as_datetime,as_timestamp=as_timestamp,
            as_local=lambda d:d.astimezone(TZ),is_number=is_number)
        count=0
        for cap in self.registry.values():
            slots=slots_for(cap,now)
            with self.subTest(mode=mode,cap=cap["id"],date=now.date()):
                req=request_for(cap,SimpleNamespace(capability=cap["id"],slots=slots),self.registry,now.date())
                actual=(await evaluate(req,self.bindings,self.reader,now)).speech
                expected=self.template.render(**globals,**slots).strip()
                self.assertEqual(actual,expected)
                count+=1
        self.assertEqual(count,136)
    async def test_all_136_across_eight_profiles(self):
        for mode in ("normal","zero","negative","missing","stale","duplicate","invalid","unbilled"):
            await self.check_all(NOW,mode)
    async def test_year_boundary_and_leap_month(self):
        for now in (datetime(2026,1,15,17,tzinfo=TZ),datetime(2024,2,29,17,tzinfo=TZ)):
            await self.check_all(now,"normal")
    def test_schema_rejects_changed_logic(self):
        with self.assertRaises(ValueError):
            extract(SOURCE.replace("7200","3600"),self.reader)
    def test_schema_rejects_cross_account_changes(self):
        with self.assertRaises(ValueError):
            extract(SOURCE.replace("sensor.electricity_charge_balance_9922","sensor.electricity_charge_balance_9911"),self.reader)
    async def test_read_only_aligned_snapshot(self):
        cap=self.registry["utility.electric.j.basic.balance"]
        req=request_for(cap,SimpleNamespace(capability=cap["id"],slots=cap["slots"]),self.registry,NOW.date())
        profile(self.reader,self.bindings,NOW,"normal")
        r=await evaluate(req,self.bindings,self.reader,NOW)
        self.assertIn("24.99元",r.speech)
        self.assertEqual(self.reader.calls[-1],(self.bindings.refs["e.j.balance"],))
