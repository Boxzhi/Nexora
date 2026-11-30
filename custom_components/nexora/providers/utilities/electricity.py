"""Electricity current readings; dates are source metadata, never inferred."""
from .readings import fmt,valid,stamp,debt

def evaluate(req,b,r,now):
    name=b.labels[req.property]
    prefix="e."+req.property+"."
    balance=prefix+"balance"
    m=req.metric
    if m=="debt":
        return name+"电费："+debt(r.state(balance),True)+"。"
    if m=="update":
        return name+"电费余额记录更新时间："+stamp(r.safe_attr(balance,"last_reset"),now)+"。"
    d=b.electric[m]
    text=name+d[0]+"："+fmt(r.state(prefix+m),d[3],d[2],m!="balance")
    if d[4]:
        v=r.attr(prefix+m,d[4])
        label="数据所属日期" if m=="daily" else "数据所属年份" if m in ("year_usage","year_cost") else "账单月份"
        text+="（"+label+"："+(str(v) if valid(v) else "未知")+"）"
    return text+"。"

def roles(req):
    return ("e."+req.property+"."+("balance" if req.metric in ("debt","update") else req.metric),)
