"""Read-only historical cache interpretation with explicit calendar coverage."""
from collections.abc import Mapping
from datetime import date
from .readings import fmt,number,parse_stamp,stamp

def roles(req):
    return ("h."+req.property,) if req.kind=="e" else ("h.g",) if req.kind=="g" else ("w.bill",)

def date_key(v,monthly):
    if not isinstance(v,str):
        return None
    try:
        d=date.fromisoformat(v+"-01" if monthly else v)
        return d if (d.isoformat()[:7] if monthly else d.isoformat())==v else None
    except ValueError:
        return None

def rows(raw,kind,cost,today,monthly):
    result={}
    if not isinstance(raw,(tuple,list)):
        return result
    # Bounded cache sizes are an upstream contract; reject unexpectedly large input.
    if len(raw)>2000:
        raise ValueError("Utility cache size exceeded")
    for row in raw:
        if not isinstance(row,Mapping):
            continue
        if kind=="w":
            s=str(row.get("CBNY",""))
            key=s[:4]+"-"+s[4:]
            value=row.get("ZJJE" if cost else "FBYSL")
        else:
            key=str(row.get("period",""))
            value=row.get("value" if kind=="g" else "charge" if cost and monthly else "usage")
        d=date_key(key,monthly)
        if d is not None and d<=today:
            result.setdefault(key,[]).append(value)
    return result

def unique_value(values):
    return number(values[0]) if len(values)==1 else None

def range_text(keys,monthly):
    if not keys:
        return "暂无数据"
    a,b=date_key(keys[0],monthly),date_key(keys[-1],monthly)
    size=(b.year-a.year)*12+b.month-a.month+1 if monthly else (b-a).days+1
    unit="个月" if monthly else "天"
    return f"{keys[0]}至{keys[-1]}，共{len(keys)}{unit}，范围内缺少{size-len(keys)}{unit}"

def latest_electricity(req,b,r,now):
    """Latest formal SGCC month, using one consistent history snapshot.

    Choose the newest actual period, never an entity reset date or an older
    valid value substituted for an invalid latest bill.
    """
    label=b.labels[req.property]
    role="h."+req.property
    descriptor=b.electric[req.metric]
    if r.state(role)!="ready":
        return label+("历史数据源尚未配置。" if r.state(role)=="unconfigured" else "历史数据源暂不可用。")
    monthly=rows(r.attr(role,"monthly"),"e",req.metric=="latest_cost",now.date(),True)
    if not monthly:
        return label+"暂无有效月度账单。"
    period=max(monthly)
    values=monthly[period]
    if len(values)!=1:
        return label+descriptor[0]+"：存在重复记录，暂无法确认（账单月份："+period+"）。"
    return label+descriptor[0]+"："+fmt(values[0],descriptor[3],descriptor[2])+"（账单月份："+period+"）。"

def evaluate(req,b,r,now):
    u,m=req.kind,req.metric
    today=now.date()
    label=b.labels[req.property] if u=="e" else "华润燃气" if u=="g" else "抚州公用水务"
    quantity={"e":"用电量","g":"用气量","w":"用水量"}[u]
    fee={"e":"电费","g":"燃气费","w":"水费"}[u]
    unit={"e":"度","g":"立方米","w":"吨"}[u]
    cost=m.endswith("_cost")
    role=roles(req)[0]
    cache=parse_stamp(r.attr(role,"last_success")) if u in ("e","g") else None
    if u in ("e","g"):
        if r.state(role) not in ("ready","stale") or cache is None:
            if getattr(r,"direct",False):
                return label+("历史数据源尚未配置。" if r.state(role)=="unconfigured" else "历史数据源暂不可用。")
            return label+"历史数据缓存尚未就绪。"
        c=cache if cache.tzinfo is not None else cache.replace(tzinfo=now.tzinfo)
        stale=r.state(role)!="ready" or (now-c).total_seconds()>7200
    else:
        if not r.available(role):
            return label+"历史数据不可用。"
        stale=False
    raw=r.attr(role,"monthly" if u=="e" else ("charge" if cost else "usage") if u=="g" else "recent_bills")
    monthly=rows(raw,u,cost,today,True)
    daily=rows(r.attr(role,"daily"),u,False,today,False) if u=="e" else {}
    months,days=sorted(monthly),sorted(daily)
    kind="money" if cost else "num"
    out_unit="元" if cost else unit
    curmonth=today.isoformat()[:7]
    if m=="h_coverage":
        text=label+"历史账单："+range_text(months,True)
        if u=="e":
            text+="；每日用电："+range_text(days,False)
    elif m=="h_day":
        key=f"{req.year:04d}-{req.month:02d}-{req.day:02d}"
        text=label+key+"用电量："
        rr=daily.get(key,[])
        if date_key(key,False) is None:
            text+="日期无效"
        elif key>today.isoformat():
            text+="该日期尚未到来"
        elif len(rr)==1:
            text+=fmt(rr[0],"num","度")
        elif len(rr)>1:
            text+="存在重复记录，暂无法确认"
        elif days and key>days[-1]:
            text+=f"数据尚未获取（最新记录：{days[-1]}）"
        elif days and key<days[0]:
            text+=f"超出每日历史覆盖范围（最早记录：{days[0]}）"
        else:
            text+="暂无该日有效记录"
    elif m in ("h_year_usage","h_year_cost"):
        y=req.year
        limit=12 if y<today.year else today.month if y==today.year and curmonth in monthly else today.month-1 if y==today.year else 0
        values=[]
        missing=[]
        for mo in range(1,limit+1):
            v=unique_value(monthly.get(f"{y:04d}-{mo:02d}",[]))
            if v is None:
                missing.append(str(mo))
            else:
                values.append(v)
        text=f"{label}{y}年账单累计{fee if cost else quantity}："
        if y>today.year:
            text+="该年份尚未到来"
        elif not values:
            text+="暂无有效账单数据"
        else:
            text+=fmt(sum(values),kind,out_unit)+f"（{len(values)}期有效账单"
            if missing:
                text+="；缺失或异常月份："+"、".join(missing)+"月，仅为已知账单合计"
            if y==today.year and limit<today.month:
                text+="；本月暂无账单"
            text+="）"
    else:
        y,mo=req.year,req.month
        key=f"{y:04d}-{mo:02d}"
        rr=monthly.get(key,[])
        use_days=u=="e" and not cost and (m=="h_avg" or (key==curmonth and not rr))
        text=f"{label}{y}年{mo}月"+("日均用电量" if m=="h_avg" else fee if cost else quantity)+"："
        if key>curmonth:
            text+="该月份尚未到来"
        elif use_days:
            vals=[(k,unique_value(daily[k])) for k in days if k[:7]==key]
            vals=[(k,v) for k,v in vals if v is not None]
            if not vals:
                text+="暂无有效每日记录"
            else:
                total=sum(v for _,v in vals)
                last=vals[-1][0]
                gaps=(date.fromisoformat(last)-date(y,mo,1)).days+1-len(vals)
                text+=(f"{total/len(vals):.2f}度" if m=="h_avg" else fmt(total,"num","度"))+f"（截至{last}，{len(vals)}天有效记录"
                if gaps>0:
                    text+=f"，缺失或异常{gaps}天，仅按已知记录统计"
                text+="）"
        elif len(rr)==1:
            text+=fmt(rr[0],kind,out_unit)+"（月度账单）"
        elif len(rr)>1:
            text+="存在重复记录，暂无法确认"
        else:
            text+="暂无该月正式账单"
    if stale:
        text+="；缓存非最新（最后成功读取："+stamp(cache,now)+"）"
    return text+"。"
