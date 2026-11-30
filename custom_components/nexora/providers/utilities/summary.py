"""Scope-preserving aggregate account replies."""
from .readings import fmt,number,debt,stamp
from .water import water_debt,water_update

def roles(req):
    props=("j","l") if req.period=="all" else (req.property,)
    result=["e."+p+".balance" for p in props]
    if req.property=="j" or req.period=="all":
        if req.metric=="updates":
            result.extend(("g.update","w.balance","w.bill"))
        elif req.metric=="debts":
            result.extend(("g.debt","w.balance"))
        else:
            result.extend(("g.balance","w.balance"))
    return tuple(result)

def low(label,v):
    n=number(v,False)
    hint="暂无法判断" if n is None else "低于25元，建议尽快充值" if n<25 else "低于50元，建议适时充值" if n<50 else "余额正常"
    return label+"："+fmt(v,"money","元",False)+"，"+hint

def evaluate(req,b,r,now):
    m=req.metric
    props=("j","l") if req.period=="all" else (req.property,)
    entries=[]
    for p in props:
        role="e."+p+".balance"
        name=b.labels[p]+"电费"
        v=r.state(role)
        if m=="balances":
            entries.append(name+"余额"+fmt(v,"money","元",False))
        elif m=="debts":
            entries.append(name+"："+debt(v,True))
        elif m=="low":
            entries.append(low(name,v))
        elif m=="updates":
            entries.append(name+"余额记录更新时间："+stamp(r.safe_attr(role,"last_reset"),now))
        else:
            raise ValueError("Unknown aggregate metric")
    if req.property=="j" or req.period=="all":
        if m=="balances":
            entries.extend(("燃气费余额"+fmt(r.state("g.balance"),"money","元",False),"水费余额"+fmt(r.state("w.balance"),"money","元",False)))
        elif m=="debts":
            entries.extend(("燃气："+debt(r.state("g.debt")),"水务："+water_debt(r)))
        elif m=="low":
            entries.extend((low("燃气费",r.state("g.balance")),low("水费",r.state("w.balance"))))
        elif m=="updates":
            entries.extend(("燃气数据抓取时间："+stamp(r.state("g.update"),now),"水务"+water_update(r,now)))
    else:
        entries.append(b.labels["l"]+"暂未配置水务及燃气账户")
    return "；".join(entries)+"。"
