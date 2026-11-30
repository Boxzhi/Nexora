"""Sensor-specific occupancy semantics; duration always comes from the device."""
import re
from .readings import fmt,valid
from .environment import envstats

PRESENT="检测到人体"
ABSENT="未检测到人体"
UNKNOWN="状态无法确认"
def presence(d,r,n):
    i=d["rooms"][n]
    s=r.state(i["presence"])
    es3=re.fullmatch(r"有人_([1-9][0-9]{0,2})",s) if i["kind"]=="es3" else None
    if s=="有人" or (es3 and 2<=int(es3[1])<=255) or (i["kind"]=="radar" and s=="SomeOne"):
        return PRESENT
    if s=="无人" or (i["kind"]=="radar" and s=="NoOne"):
        return ABSENT
    return UNKNOWN

def evaluate(req,d,r):
    q,t=req.query,req.target
    rooms=d["rooms"]
    if q=="presence":
        return t+"："+presence(d,r,t)+"。"
    if q=="presence_all":
        return "；".join(n+"："+presence(d,r,n) for n in rooms)+"。"
    if q in ("duration","duration_present","duration_absent"):
        if rooms[t]["kind"]=="es5":
            return "暂不支持该全屋查询。"
        s=presence(d,r,t)
        text=t+"："+s
        if s==UNKNOWN:
            return text+"，持续时间数据不可用。"
        if q=="duration_present" and s==ABSENT:
            return text+"，当前没有持续的有人状态。"
        if q=="duration_absent" and s==PRESENT:
            return text+"，当前没有持续的无人状态。"
        v=r.state(rooms[t]["present" if s==PRESENT else "absent"])
        return text+("，设备报告已持续"+fmt(v,"分钟") if valid(v,0,1000000) else "，持续时间数据不可用")+"。"
    if q=="lux":
        return t+"光照度："+fmt(r.state(rooms[t]["lux"]),"勒克斯",0,200000)+"。"
    if q=="lux_all":
        return "；".join(n+"："+fmt(r.state(i["lux"]),"勒克斯",0,200000) for n,i in rooms.items())+"。"
    return envstats(d,r,"lux",q.split("_",1)[1])
