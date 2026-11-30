"""Battery reporting; unavailable values are not zero."""
from .readings import fmt,valid

def battery(d,r,n):
    return n+"："+fmt(r.state(d["batteries"][n]),"%",0,100)

def batlow(d,r):
    low=[]
    unknown=[]
    for n,e in d["batteries"].items():
        v=r.state(e)
        if not valid(v,0,100):
            unknown.append(n)
        elif float(v)<20:
            low.append(n+fmt(v,"%"))
    text="低电量："+"、".join(low) if low else "暂无确认的低电量设备" if unknown else "暂无电量低于20%的智能家居设备"
    return text+("；数据不可用："+"、".join(unknown) if unknown else "")+"。"

def evaluate(req,d,r):
    if req.query=="battery":
        return battery(d,r,req.target)+"。"
    if req.query=="batteries":
        return "；".join(battery(d,r,n) for n in d["batteries"])+"。"
    return batlow(d,r)
