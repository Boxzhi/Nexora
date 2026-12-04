"""Door and curtain state; historical events are never current state."""
from datetime import datetime,timezone
from .readings import fmt,valid

def timestamp(v):
    try:
        if not isinstance(v,str):
            return None
        d=datetime.fromisoformat(v.replace("Z","+00:00"))
        # HA event state is timezone-aware. Reject malformed/naive event data.
        return d.timestamp() if d.tzinfo is not None else None
    except (ValueError,TypeError,OverflowError,OSError):
        return None

def lockstate(d,r):
    s=r.state(d["lock"])
    return next((x for x in ("已上锁","已开锁","门未关","门虚掩") if x in s),"状态无法确认")

def lockreply(d,r,op):
    s=r.state(d["lock"])
    l=lockstate(d,r)
    if op=="lock":
        text="入户门锁："+l
        if s=="unknown":
            a=str(r.attr(d["lockevent"],"锁动作"))
            if a in ("1","2") and timestamp(r.state(d["lockevent"])) is not None:
                text+="；最近一次事件为"+("上锁" if a=="1" else "开锁")+"（历史记录，不代表当前状态）"
        return text+"。"
    if op=="door":
        text=l if l in ("门未关","门虚掩") else "门锁报告已上锁，未配置独立入户门磁" if l=="已上锁" else "已开锁，但门是否关闭无法确认" if l=="已开锁" else "状态无法确认"
        return "入户门："+text+"。"
    key="反锁" if op=="deadbolt" else "童锁"
    result="已开启" if l=="已上锁" and key+"：1" in s else "未开启" if l=="已上锁" and key+"：0" in s else "状态无法确认"
    return "门锁"+key+"："+result+"。"

def curtain_name(d,n):
    return d.get("curtain_names",{}).get(n,n+"窗帘")

def curtain_status(state,position=None,*,explicit_position=False):
    """One display contract for status, position and whole-home overview."""
    label={"open":"已打开","closed":"已关闭","opening":"正在打开","closing":"正在关闭"}.get(state)
    if label is None:
        return "状态未知"
    if not valid(position,0,100):
        return label+("（位置未知）" if explicit_position else "")
    amount=float(position)
    position_text=fmt(position,"%",0,100)
    if (state=="open" and amount==0) or (state=="closed" and amount!=0):
        return label+"（位置"+position_text+"，状态与位置不一致）"
    if explicit_position or state in ("opening","closing") or 0<amount<100:
        return label+"（"+position_text+"）"
    return label

def curtain_presentation(req,d,r):
    """Structured presentation derived from the same selected snapshot."""
    if req.query not in ("curtains","curtain","curtain_pos"):
        return None
    names=d["curtains"] if req.query=="curtains" else (req.target,)
    rows=[]
    for n in names:
        eid=d["curtains"][n]
        name=curtain_name(d,n)
        state=r.state(eid)
        position=r.attr(eid,"current_position")
        rows.append((name+"："+curtain_status(state,position),
                     name+"："+curtain_status(state,position,explicit_position=True)))
    return {"curtain_rows":tuple(rows)}

def curtain(d,r,n,pos=False):
    eid=d["curtains"][n]
    state=r.state(eid)
    label={"open":"打开","closed":"关闭","opening":"正在打开","closing":"正在关闭"}
    text=curtain_name(d,n)+"："+label.get(state,"状态无法确认")
    if pos and state in label:
        text+="，设备报告开合位置"+fmt(r.attr(eid,"current_position"),"%",0,100)
    return text+"。"

def lid_state(d,r):
    """Latched open/close event, then the verified reverse contact mapping."""
    eid=d.get("lid_event")
    when=timestamp(r.state(eid)) if eid else None
    value=r.attr(eid,"工作状态")
    if (when is not None and when<=datetime.now(timezone.utc).timestamp()
            and r.attr(eid,"event_type")=="开/关"
            and type(value) in (int,str) and str(value).strip() in ("1","2")):
        return "open" if str(value).strip()=="1" else "closed"
    return {"关着":"open","开着":"closed"}.get(r.state(d["lid"]),"unknown")

def lid_label(d,r):
    return {"open":"已打开","closed":"已合上","unknown":"状态未知"}[lid_state(d,r)]

def evaluate(req,d,r):
    q,t=req.query,req.target
    if q in ("lock","door","deadbolt","childlock"):
        return lockreply(d,r,q)
    if q=="windows":
        return "未配置窗户开合传感器，无法确认窗户状态。"+lockreply(d,r,"door")
    if q=="curtains":
        return "".join(curtain(d,r,n) for n in d["curtains"])
    if q in ("curtain","curtain_pos"):
        return curtain(d,r,t,q=="curtain_pos")
    if q=="lid":
        if "lid_event" in d:
            return "马桶盖："+lid_label(d,r)
        # The isolated legacy parity fixture has no event role.
        return "马桶盖："+{"open":"打开","closed":"关闭","unknown":"状态无法确认"}[lid_state(d,r)]+"。"
    if q=="heater":
        return "燃气热水器："+{"on":"已开启（不代表燃烧中）","off":"已关闭"}.get(r.state(d["heater"]),"状态无法确认")+"。"
    raise ValueError("Unknown access query")
