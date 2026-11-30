"""Water live balance, explicit arrears and account/bill freshness."""
from collections.abc import Mapping
from .readings import fmt,stamp,debt
LABEL="抚州公用水务"
FIELDS={"latest_usage":("本期用水量","usage","num","吨"),"latest_cost":("本期水费","charge","money","元"),"read":("最近抄表日期","read_date","text",""),"meter":("本期表读数","end_meter","num","立方米")}

def water_debt(r):
    return debt(r.safe_attr("w.balance","arrears"))

def water_update(r,now):
    return "余额抓取时间："+stamp(r.safe_attr("w.balance","last_successful_fetch"),now)+"；账单抓取时间："+stamp(r.safe_attr("w.bill","last_successful_fetch"),now)

def roles(req):
    if req.metric in ("balance","debt"):
        return ("w.balance",)
    if req.metric=="update":
        return ("w.balance","w.bill")
    return ("w.bill",)

def evaluate(req,b,r,now):
    m=req.metric
    if m=="balance":
        return LABEL+"账户余额："+fmt(r.state("w.balance"),"money","元",False)+"。"
    if m=="debt":
        return LABEL+"："+water_debt(r)+"。"
    if m=="update":
        return LABEL+water_update(r,now)+"。"
    if m in FIELDS:
        label,attr,kind,unit=FIELDS[m]
        text=LABEL+label+"："+fmt(r.safe_attr("w.bill",attr),kind,unit)
        if m!="read":
            text+="（账单月份："+fmt(r.safe_attr("w.bill","billing_month"),"text")+"）"
        return text+"。"
    if m in ("history_usage","history_cost"):
        usage=m=="history_usage"
        key=f"{req.year:04d}{req.month:02d}"
        raw=r.safe_attr("w.bill","recent_bills")
        rows=[x for x in raw if isinstance(x,Mapping) and str(x.get("CBNY"))==key] if isinstance(raw,(tuple,list)) else []
        text=f"{LABEL}{req.year}年{req.month}月账单"+("用水量" if usage else "水费")+"："
        if len(rows)==1:
            text+=fmt(rows[0].get("FBYSL" if usage else "ZJJE"),"num" if usage else "money","吨" if usage else "元")
        elif rows:
            text+="存在多条记录，暂无法确认"
        else:
            text+="暂无该月账单数据"
        return text+"。"
    raise ValueError("Unknown water metric")
