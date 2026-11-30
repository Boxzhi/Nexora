"""Independent room climate statistics and exact valid-value coverage."""
from math import floor
from .readings import fmt,valid

def env(d,r,n,k):
    temp=k=="temp"
    return n+("温度" if temp else "湿度")+"："+fmt(r.state(d["climate"][n][k]),"℃" if temp else "%",-40 if temp else 0,80 if temp else 100)

def envstats(d,r,k,op):
    unit,label,lo,hi={"temp":("℃","温度",-40,80),"hum":("%","湿度",0,100),"lux":("勒克斯","光照度",0,200000)}[k]
    items=d["rooms"] if k=="lux" else d["climate"]
    rows=[]
    missing=[]
    for n,i in items.items():
        v=r.state(i[k])
        if valid(v,lo,hi):
            rows.append((n,float(v)))
        else:
            missing.append(n)
    if not rows:
        return label+"数据不可用。"
    if op=="avg":
        v=floor(sum(v for _,v in rows)/len(rows)*10+0.5)/10
        text=f"{len(rows)}个有效监测区域平均{label}："+f"{v:.1f}".rstrip("0").rstrip(".")+unit
    else:
        v=(max if op=="max" else min)(v for _,v in rows)
        text=label+("最高" if op=="max" else "最低")+"的有效监测区域："+"、".join(n for n,x in rows if x==v)+"，"+fmt(v,unit,-40,200000)
    return text+("；数据不可用："+"、".join(missing) if missing else "")+"。"

def evaluate(req,d,r):
    q,t=req.query,req.target
    if q=="temp" and t=="卫生间":
        eid=d["app"]["b"]["main"]
        value=fmt(r.attr(eid,"current_temperature"),"℃",-30,80) if r.state(eid) in ("auto","off") else "数据不可用"
        return "卫生间浴霸报告温度："+value+"（非独立实时室温）。"
    if q in ("temp","hum"):
        return env(d,r,t,q)+"。"
    if q=="room_env":
        return env(d,r,t,"temp")+"，"+env(d,r,t,"hum")+"。"
    if q=="env":
        return "".join(env(d,r,n,"temp")+"，"+env(d,r,n,"hum")+"；" for n in d["climate"])+envstats(d,r,"temp","avg")+envstats(d,r,"hum","avg")
    k,op=q.split("_",1)
    return envstats(d,r,k,op)
