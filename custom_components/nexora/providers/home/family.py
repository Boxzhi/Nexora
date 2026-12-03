"""Wi-Fi based status; never equate a tracker to physical presence."""
def wifi(d,r,n):
    states=[r.state(e) for e in d["family"][n]]
    if not states:
        return "未配置追踪设备"
    if "home" in states:
        return "已连接家庭Wi-Fi"
    if all(s=="not_home" for s in states):
        return "未连接家庭Wi-Fi"
    return "状态无法确认"

def family(d,r):
    groups={s:[] for s in ("已连接家庭Wi-Fi","未连接家庭Wi-Fi","状态无法确认","未配置追踪设备")}
    for n in d["family"]:
        groups[wifi(d,r,n)].append(n)
    on,off,unknown,missing=groups.values()
    return (f"家庭Wi-Fi：{len(on)}位成员的设备已连接"+("："+"、".join(on) if on else "")
            +f"；{len(off)}位未连接"+("："+"、".join(off) if off else "")
            +("；状态无法确认："+"、".join(unknown) if unknown else "")
            +("；未配置："+"、".join(missing) if missing else "")+"。Wi-Fi仅供在家判断参考。")

def evaluate(req,d,r):
    if req.query=="person":
        return req.target+"："+wifi(d,r,req.target)+"。Wi-Fi仅供在家判断参考。"
    return family(d,r)


# RC.4 verified Wi-Fi member presentation. Keep the older raw provider
# functions above for legacy/parity checks; production uses one snapshot.
from datetime import datetime,timedelta
from .bindings import FAMILY
from .presence_history import KNOWN

HISTORY_NOTE="部分状态来自历史记录"
FAMILY_TITLE="家庭成员（Wi-Fi）"

def transition_time(at,now):
    """Only an actual verified transition, formatted in HA's local zone."""
    if at is None:
        return ""
    try:
        dt=datetime.fromtimestamp(at,now.tzinfo)
        if dt>now:
            return ""
    except (TypeError,ValueError,OverflowError,OSError):
        return ""
    day=dt.date()
    if day==now.date():
        prefix="今日"
    elif day==now.date()-timedelta(days=1):
        prefix="昨日"
    else:
        prefix=dt.strftime("%m-%d" if dt.year==now.year else "%Y-%m-%d")
    return prefix+" "+dt.strftime("%H:%M")

def member_label(value):
    if value is None or not value.configured:
        return "未配置"
    return {"home":"已连接","not_home":"未连接"}.get(value.presence.state,"状态未知")

def member_line(name,value,now,*,standalone=False):
    label=member_label(value)
    if standalone and label in ("已连接","未连接"):
        label+="家庭 Wi-Fi"
    if value is not None and value.configured and value.presence.state in KNOWN:
        at=transition_time(value.presence.changed_at,now)
        if at:
            label+="（"+at+"）"
    return name+"："+label

def member_lines(values,now):
    lines=[member_line(n,values.get(n),now) for n in FAMILY]
    if any(values.get(n) is not None and values[n].configured and values[n].presence.stale
           and values[n].presence.state in KNOWN for n in FAMILY):
        lines.extend(("",HISTORY_NOTE))
    return lines

def render_snapshot(req,values,now):
    if req.query=="person":
        value=values.get(req.target)
        line=member_line(req.target,value,now,standalone=True)
        if value is not None and value.configured and value.presence.stale and value.presence.state in KNOWN:
            line+="\n\n"+HISTORY_NOTE
        return line
    if req.query=="family_count":
        labels=[member_label(values.get(n)) for n in FAMILY]
        lines=[label+"："+str(labels.count(label))+"人" for label in ("已连接","未连接","状态未知","未配置")]
        lines=[line for line in lines if not line.endswith("：0人") or line.startswith("已连接：")]
        if any(v.configured and v.presence.stale and v.presence.state in KNOWN for v in values.values()):
            lines.extend(("",HISTORY_NOTE))
        return "家庭 Wi-Fi 连接人数\n\n"+"\n".join(lines)
    if req.query=="family":
        return FAMILY_TITLE+"\n\n"+"\n".join(member_lines(values,now))
    raise ValueError("Unsupported member snapshot query")
