"""Gas live bills, explicit arrears, freshness-gated payments and tiers."""
from .readings import fmt,number,stamp,debt

LABEL="华润燃气"
def roles(req,b):
    m=req.metric
    if m=="tier":
        return ("g.fresh","g.status","g.tier1_remaining","g.tier2_remaining")
    if m=="payment_update":
        return ("g.payment_update","g.payfresh")
    if m in ("debt","update"):
        return ("g."+m,)
    d=b.gas[m]
    extra={"tier":("g.fresh","g.status"),"pay":("g.payfresh",),"bill":("g.bill_month",),"prior":("g.prior_read",)}.get(d[4],())
    return ("g."+m,*extra)

def evaluate(req,b,r,now):
    m=req.metric
    fresh=r.state("g.fresh")=="fresh" and r.state("g.status")=="正常"
    payfresh=r.state("g.payfresh")=="fresh"
    if m=="tier":
        a=number(r.state("g.tier1_remaining"))
        c=number(r.state("g.tier2_remaining"))
        if not fresh or a is None or c is None:
            return LABEL+"当前阶梯暂无法确认。"
        level=1 if a>0 else 2 if c>0 else 3
        return f"{LABEL}按最近阶梯数据处于第{level}阶梯；第一阶梯剩余{fmt(a,'num','立方米')}，第二阶梯剩余{fmt(c,'num','立方米')}。"
    if m=="update":
        return LABEL+"数据抓取时间："+stamp(r.state("g.update"),now)+"。"
    if m=="payment_update":
        return LABEL+"缴费历史更新时间："+stamp(r.state("g.payment_update"),now)+("（非最新状态）" if not payfresh else "")+"。"
    if m=="debt":
        return LABEL+"："+debt(r.state("g.debt"))+"。"
    d=b.gas[m]
    prefix=LABEL+d[0]+"："
    if (d[4]=="tier" and not fresh) or (d[4]=="pay" and not payfresh):
        return prefix+"数据非最新，暂无法确认。"
    value=fmt(r.state("g."+m),d[3],d[2],m!="balance")
    if d[4]=="bill":
        value+="（账单月份："+fmt(r.state("g.bill_month"),"text")+"）"
    elif d[4]=="prior":
        value+="（抄表日期："+fmt(r.state("g.prior_read"),"text")+"）"
    return prefix+value+"。"
