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

def dynamic_curtains(d):
    """One list per actual device; migrated aliases are not repeated."""
    rows=d.get("openings",{})
    migrated={row["legacy_target"] for row in rows.values()
              if row["kind"]=="curtain" and row["legacy_target"]}
    result=[(curtain_name(d,n),eid) for n,eid in d["curtains"].items()
            if eid is not None and "home.curtain."+n not in migrated]
    result.extend((row["name"],row.get("cover")) for row in rows.values()
                  if row["kind"]=="curtain")
    return tuple(result)

def opening_overview_rows(d):
    """Selected configured openings, sorted by category; no duplicate legacy aliases."""
    rows=d.get("openings",{})
    if not rows and not d.get("dynamic_openings"):
        return None
    migrated={row["legacy_target"] for row in rows.values() if row["legacy_target"]}
    selected=[]
    for n,eid in d["curtains"].items():
        cid="home.curtain."+n
        if cid in d.get("legacy_opening_groups",()) and cid not in migrated:
            selected.append({"name":curtain_name(d,n),"kind":"curtain","cover":eid})
    for row in rows.values():
        if row["include_overview"] and row["kind"]=="curtain":
            selected.append(row)
    for category in ("window","door","garage","other"):
        for row in rows.values():
            if not row["include_overview"] or row["kind"]!="contact":
                continue
            purpose=row["purpose"]
            if purpose==category or category=="other" and purpose not in ("window","door","garage"):
                selected.append(row)
    if "home.lid" in d.get("legacy_opening_groups",()) and "home.lid" not in migrated:
        selected.append({"name":"马桶盖","kind":"legacy_lid","contact":d["lid"],"lid_event":d.get("lid_event")})
    return tuple(selected)

def opening_overview_ids(d):
    rows=opening_overview_rows(d)
    if rows is None:
        return (*d["curtains"].values(),d["lid"],*([d["lid_event"]] if "lid_event" in d else []))
    return tuple(row.get(key) for row in rows for key in ("cover","contact","lid_event"))

def opening_safety_rows(d):
    return tuple(row for row in d.get("openings",{}).values()
                 if row["kind"]=="contact" and row["include_safety"])

def opening_selection(req,d):
    """Validated dynamic target selection. Never accept an entity ID as target."""
    rows=d.get("openings",{})
    q,t=req.query,req.target
    if q in ("opening_state","opening_position"):
        if t not in rows or q=="opening_position" and rows[t]["kind"]!="curtain":
            raise ValueError("Unconfigured opening target")
        return (rows[t],)
    if t!="all":
        raise ValueError("Invalid opening aggregate target")
    if q in ("windows","windows_open"):
        return tuple(row for row in rows.values() if row["purpose"]=="window")
    if q=="opening_doors":
        return tuple(row for row in rows.values() if row["purpose"] in ("door","garage"))
    if q=="opening_other":
        return tuple(row for row in rows.values() if row["kind"]=="contact" and
                     row["purpose"] not in ("window","door","garage"))
    if q in ("opening_all","opening_open"):
        return tuple(rows.values())
    raise ValueError("Unsupported opening query")

def opening_label(row,r,*,explicit_position=False):
    if row["kind"]=="curtain":
        eid=row.get("cover")
        return curtain_status(r.state(eid),r.attr(eid,"current_position"),
                              explicit_position=explicit_position)
    state=r.state(row.get("contact"))
    if row.get("event_strategy")=="legacy_lid" and row.get("lid_event"):
        eid=row["lid_event"]
        when=timestamp(r.state(eid))
        value=r.attr(eid,"工作状态")
        # The special event contract is retained only while its state is
        # available; an unknown event is not evidence of a live contact.
        if (when is not None and when<=datetime.now(timezone.utc).timestamp()
                and r.attr(eid,"event_type")=="开/关"
                and type(value) in (int,str) and str(value).strip() in ("1","2")):
            return "已打开" if str(value).strip()=="1" else "已合上"
    if state==row.get("open_value"):
        return "已打开"
    if state==row.get("closed_value"):
        return "已合上" if row["purpose"]=="lid" else "已关闭"
    return "状态未知"

def opening_reply(req,d,r):
    selected=opening_selection(req,d)
    q=req.query
    if not selected:
        return {"windows":"未配置窗户开合传感器","opening_doors":"未配置房门开合传感器",
                "opening_other":"未配置其他开合设备","opening_all":"未配置开合设备"}[q]
    if q in ("windows_open","opening_open"):
        labels=[(row["name"],opening_label(row,r)) for row in selected]
        opened=[n+"："+v for n,v in labels if v.startswith(("已打开","正在打开","正在关闭")) and "不一致" not in v]
        uncertain=[n+"："+v for n,v in labels if v=="状态未知" or "不一致" in v]
        title="未关闭的已监测窗户" if q=="windows_open" else "未关闭的开合设备"
        lines=opened or ["未确认有设备打开" if uncertain else "均已关闭"]
        return title+"\n\n"+"\n".join(lines+uncertain)
    lines=[row["name"]+"："+opening_label(row,r,explicit_position=q=="opening_position") for row in selected]
    title={"windows":"已监测窗户状态","opening_doors":"已监测房门状态",
           "opening_other":"其他开合设备","opening_all":"开合设备状态"}.get(q)
    return (title+"\n\n" if title else "")+"\n".join(lines)

def curtain_presentation(req,d,r):
    """Structured presentation derived from the same selected snapshot."""
    if req.query not in ("curtains","curtain","curtain_pos"):
        return None
    names=d["curtains"] if req.query=="curtains" else (req.target,)
    selected=dynamic_curtains(d) if req.query=="curtains" and any(
        row["kind"]=="curtain" for row in d.get("openings",{}).values()) else tuple(
        (curtain_name(d,n),d["curtains"][n]) for n in names)
    rows=[]
    for name,eid in selected:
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
        if "openings" in d:
            return opening_reply(req,d,r)
        # Retain isolated historical parity fixtures; production projections
        # always contain the opening registry and never infer windows from locks.
        return "未配置窗户开合传感器，无法确认窗户状态。"+lockreply(d,r,"door")
    if q in ("opening_state","opening_position","opening_doors","opening_other","opening_all","windows_open","opening_open"):
        return opening_reply(req,d,r)
    if q=="curtains":
        if any(row["kind"]=="curtain" for row in d.get("openings",{}).values()):
            return "全屋窗帘状态\n\n"+"\n".join(name+"："+curtain_status(
                r.state(eid),r.attr(eid,"current_position")) for name,eid in dynamic_curtains(d))
        return "".join(curtain(d,r,n) for n in d["curtains"])
    if q in ("curtain","curtain_pos"):
        return curtain(d,r,t,q=="curtain_pos")
    if q=="lid":
        migrated=next((row for row in d.get("openings",{}).values()
                       if row["legacy_target"]=="home.lid"),None)
        if migrated:
            return migrated["name"]+"："+opening_label(migrated,r)
        if "lid_event" in d:
            return "马桶盖："+lid_label(d,r)
        # The isolated legacy parity fixture has no event role.
        return "马桶盖："+{"open":"打开","closed":"关闭","unknown":"状态无法确认"}[lid_state(d,r)]+"。"
    if q=="heater":
        return "燃气热水器："+{"on":"已开启（不代表燃烧中）","off":"已关闭"}.get(r.state(d["heater"]),"状态无法确认")+"。"
    raise ValueError("Unknown access query")
