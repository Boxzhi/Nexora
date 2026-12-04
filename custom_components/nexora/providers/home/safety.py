"""Scope-aware safety and fault summaries, distinguishing unknown from normal."""
from .access import lockstate,opening_safety_rows,opening_label
from .readings import BAD,fmt,number,valid

def wet(d,r,n):
    return {"是":"检测到浸水","否":"未检测到浸水"}.get(r.state(d["water"][n]),"状态无法确认")

def alert_items(d,r,kind):
    A=d["app"]
    a=[]
    u=[]
    if kind in ("safety","faults","all"):
        if kind!="faults":
            for n in d["water"]:
                s=wet(d,r,n)
                if s=="检测到浸水":
                    a.append(n+"检测到浸水")
                elif s=="状态无法确认":
                    u.append(n+"水浸")
            l=lockstate(d,r)
            if l in ("门未关","门虚掩","已开锁"):
                a.append("入户门锁"+l)
            elif l=="状态无法确认":
                u.append("入户门锁")
            for row in opening_safety_rows(d):
                label=opening_label(row,r)
                if label=="已打开":
                    a.append(row["name"]+"未关闭")
                elif label=="状态未知":
                    u.append(row["name"]+"开合状态")
        for eid,n,ok in ((A["b"]["fault"],"浴霸","No Faults"),(A["a"]["fault"],"晾衣机","无故障"),(d["protector"],"总进线保护器","无故障")):
            s=r.state(eid)
            if s in BAD:
                u.append(n+"故障状态")
            elif s!=ok:
                a.append(n+"报告故障："+s)
        f,b=(number(r.state(A["p"][k])) for k in ("fault","bits"))
        if (f is not None and f!=0) or (b is not None and b!=0):
            a.append("净水器报告故障")
        elif f is None or b is None:
            u.append("净水器故障状态")
        wp=r.state(A["w"]["power"])
        ph=r.state(A["w"]["phase"])
        msg=r.state(A["w"]["message"])
        if wp=="on":
            if any(k in ph for k in ("故障","异常","错误","报警")):
                a.append("洗衣机异常阶段："+ph)
            elif ph in BAD or msg in BAD:
                u.append("洗衣机提示或阶段")
            elif msg!="无":
                a.append("洗衣机提示："+msg)
        elif wp!="off":
            u.append("洗衣机状态")
    if kind in ("utility","all"):
        for n,eid in d["utility"].items():
            v=number(r.state(eid))
            debt=(number(r.state(d["gasdebt"])) if n=="燃气费" else
                  number(r.attr(eid,"arrears")) if n=="水费" and v is not None else
                  -v if n not in ("燃气费","水费") and v is not None else None)
            if debt is not None and debt>0:
                a.append(n+f"欠费{debt:.2f}元")
            else:
                if debt is None:
                    u.append(n+"欠费情况")
                if v is None:
                    u.append(n+"余额")
                elif v<50:
                    a.append(n+("余额过低" if v<25 else "余额不足")+f"{v:.2f}元")
    if kind=="all":
        for k,n in (("ppc","PPC"),("ro","RO")):
            v=r.state(A["p"][k])
            if not valid(v,0,100):
                u.append(n+"滤芯寿命")
            elif float(v)<15:
                a.append(n+"滤芯寿命"+fmt(v,"%")+"，建议更换")
        for n,eid in d["batteries"].items():
            v=r.state(eid)
            if not valid(v,0,100):
                u.append(n+"电量")
            elif float(v)<20:
                a.append(n+"低电量"+fmt(v,"%"))
    return a,list(dict.fromkeys(u))

def alerts(d,r,kind):
    a,u=alert_items(d,r,kind)
    no_alert={"utility":"已监测账户暂无欠费或余额不足","faults":"已监测设备未报告故障","safety":"已监测安全项目未报告异常","all":"已监测项目未报告异常"}
    text="需要注意："+"；".join(a) if a else "未确认到异常，但部分项目无法核实" if u else no_alert[kind]
    text+=("；数据不可用："+"、".join(dict.fromkeys(u)) if u else "")+"。"
    if kind in ("all","safety"):
        if any(row["purpose"]=="window" for row in opening_safety_rows(d)):
            text+="未监测实时烟雾和燃气泄漏；洗衣机关机时不判断故障。"
        else:
            text+="未监测窗户、实时烟雾和燃气泄漏；洗衣机关机时不判断故障。"
    elif kind=="faults":
        text+="洗衣机提示不代表完整故障诊断，关机时不判断故障。"
    return text

def evaluate(req,d,r):
    if req.query=="water":
        return req.target+"："+wet(d,r,req.target)+"。"
    if req.query=="water_all":
        return "；".join(n+"："+wet(d,r,n) for n in d["water"])+"。"
    return alerts(d,r,"all" if req.query=="alerts" else req.query)
