"""Preserve the verified Home template's cross-module reporting scopes."""
from .family import family
from .access import lockreply,timestamp
from .environment import envstats
from .readings import valid
from .safety import alerts

def light_summary(d,r):
    on,off,u=[],[],[]
    configured={n:e for n,e in d["lights"].items() if e is not None}
    if not configured:
        return "未配置可读取的灯光角色。"
    total=len(configured)
    for n,eid in configured.items():
        s=r.state(eid)
        (on if s=="on" else off if s=="off" else u).append(n)
    label=f"{total}组灯光" if total==15 else f"可读取的{total}组已绑定灯光"
    if len(off)==total:
        return label+"均已关闭。"
    return (label+"中，" + f"{len(on)}组开启"+("："+"、".join(on) if on else "")
            +f"，{len(off)}组关闭"+("；状态无法确认："+"、".join(u) if u else "")+"。")

def app_summary(d,r,running=False,compact=False):
    A=d["app"]
    on,u=[],[]
    w=A["w"]
    p,phase,cy,mode=(r.state(w[k]) for k in ("power","phase","cycle","mode"))
    if p=="on":
        if not running:
            on.append("洗衣机已开机")
        elif phase in d["phases"] and cy=="on" and mode=="启动":
            on.append("洗衣机（"+phase+"）")
        elif not (phase in ("结束","洗衣程序运行完烘干结束","洗衣程序运行完抖散结束","预约运行中")
                  or (phase in d["phases"] and cy=="on" and mode=="暂停")
                  or (phase=="待机/未启动" and cy=="off")):
            u.append("洗衣机")
    elif p!="off":
        u.append("洗衣机")
    for k,n in (("m","主卧空调"),("s","次卧空调")):
        eid=A[k]["main"]
        s,a=r.state(eid),r.attr(eid,"hvac_action")
        if s in ("auto","cool","heat","dry","fan_only"):
            if not running or a in ("cooling","heating","drying","fan","defrosting"):
                on.append(n)
            elif a not in ("idle","off"):
                u.append(n)
        elif s!="off":
            u.append(n)
    for k,n in (("heat","浴霸暖风"),("vent","浴霸换气"),("blow","浴霸吹风")):
        s=r.state(A["b"][k])
        if s=="on":
            on.append(n)
        elif s!="off":
            u.append(n)
    st=r.state(A["b"]["sterilize"])
    if st=="杀菌进行中":
        on.append("浴霸杀菌")
    elif st not in ("Idle","杀菌完成"):
        u.append("浴霸杀菌")
    f=r.state(A["f"]["main"])
    if f=="on":
        on.append("餐厅风扇")
    elif f!="off":
        u.append("餐厅风扇")
    a=A["a"]
    v=r.state(a["speed"])
    ft,mt=(timestamp(r.state(a[k])) for k in ("final","moving"))
    fv,mv=(r.attr(a[k],"当前位置（事件上报用）") for k in ("final","moving"))
    fvalid=ft is not None and r.attr(a["final"],"event_type")=="最终位置上报" and valid(fv,0,100)
    mvalid=mt is not None and r.attr(a["moving"],"event_type")=="位置上报" and valid(mv,0,100)
    usem=mvalid and (not fvalid or mt>ft)
    if (r.state(a["main"]) not in ("open","closed","opening","closing","stopped") or r.state(a["fault"])!="无故障"
            or not valid(v,0,1000000) or not (fvalid or mvalid)):
        u.append("晾衣机升降")
    elif float(v)>0:
        on.append("晾衣机电机运行")
    elif usem:
        u.append("晾衣机升降")
    p=r.state(A["p"]["main"])
    if p=="净水中":
        on.append("净水器制水")
    elif p!="待机中":
        u.append("净水器")
    if not running:
        s=r.state(d["heater"])
        if s=="on":
            on.append("燃气热水器已开启（不代表燃烧中）")
        elif s!="off":
            u.append("燃气热水器")
    label="已监测家电运行" if compact else "已确认正在工作的项目" if running else "已确认开启或运行的项目"
    suffix="；热水器燃烧状态未统计" if compact else "；不含灯光、窗帘及热水器实际燃烧状态" if running else "；不含灯光、窗帘"
    return label+"："+("、".join(on) if on else "无")+("；状态无法确认："+"、".join(u) if u else "")+suffix+"。"

def evaluate(req,d,r):
    q=req.query
    if q=="lights":
        return light_summary(d,r)
    if q in ("apps_on","apps_running"):
        return app_summary(d,r,q=="apps_running")
    if q=="overview":
        return (family(d,r)+lockreply(d,r,"lock")+light_summary(d,r)+app_summary(d,r,True,True)
                +envstats(d,r,"temp","avg")+envstats(d,r,"hum","avg")+alerts(d,r,"all"))
    raise ValueError("Unknown home summary")

# RC.3 live overview. Standalone queries and legacy reference speech remain
# unchanged; compose these sections from attributed readings, not text guesses.
def _overview_family(d,r):
    from .family import wifi
    groups={"已连接家庭Wi-Fi":("已连接",[]),"未连接家庭Wi-Fi":("未连接",[]),
            "状态无法确认":("状态未知",[]),"未配置追踪设备":("未配置",[])}
    for n in d["family"]:
        groups[wifi(d,r,n)][1].append(n)
    return [label+"："+"、".join(names) for label,names in groups.values() if names]

def _overview_lock(d,r):
    from .access import lockstate
    lock=lockstate(d,r)
    lines=["入户门状态："+("未知" if lock=="状态无法确认" else lock)]
    if lock=="状态无法确认":
        a=str(r.attr(d["lockevent"],"锁动作"))
        if a in ("1","2") and timestamp(r.state(d["lockevent"])) is not None:
            lines.append("最近记录："+("上锁" if a=="1" else "开锁"))
    return lines

def _overview_access(d,r):
    """Non-lock openings; keep room roles and lid event priority unchanged."""
    from .access import curtain_name,lid_label
    from .readings import fmt
    lines=[]
    for n in d["curtains"]:
        eid=d["curtains"][n]
        state=r.state(eid)
        pos=r.attr(eid,"current_position")
        label={"open":"已打开","closed":"已关闭","opening":"正在打开","closing":"正在关闭"}.get(state,"状态未知")
        if state in ("open","closed","opening","closing") and valid(pos,0,100):
            amount=float(pos)
            if (state=="open" and amount==0) or (state=="closed" and amount!=0):
                label+="（位置"+fmt(pos,"%",0,100)+"，状态与位置不一致）"
            elif state in ("opening","closing") or 0<amount<100:
                label+="（"+fmt(pos,"%",0,100)+"）"
        lines.append(curtain_name(d,n)+"："+label)
    lines.append("马桶盖："+lid_label(d,r))
    return lines

def _overview_apps(d,r,remaining):
    from ..appliances.washer import classify
    from .readings import fmt,number
    A=d["app"]
    lines,unknown=[],[]
    w=A["w"]
    p,phase,cycle,mode=(r.state(w[k]) for k in ("power","phase","cycle","mode"))
    if p=="on":
        status,abnormal=classify(phase,cycle,mode)
        if status in ("正在运行","已暂停","预约等待"):
            stage={"正在运行":phase+"中","已暂停":"已暂停","预约等待":"预约等待中"}[status]
            if status=="正在运行" and phase.endswith("中"):
                stage=phase
            if status=="已暂停":
                stage+="（"+phase+"）"
            h,m=(number(r.state(remaining.get(k))) for k in ("hh","mm"))
            if h is not None and m is not None and h.is_integer() and m.is_integer() and 0<=h<=255 and 0<=m<60:
                stage+="（"+("预约剩余" if status=="预约等待" else "剩余")+str(int(h)*60+int(m))+"分钟）"
            lines.append("洗衣机："+stage)
        elif status not in ("待机","已完成") and not abnormal:
            unknown.append("洗衣机")
    elif p!="off":
        unknown.append("洗衣机")
    actions={"cooling":"制冷中","heating":"制热中","drying":"除湿中","fan":"送风中","defrosting":"化霜中"}
    for k,n in (("m","主卧空调"),("s","次卧空调")):
        eid=A[k]["main"]
        state,action=r.state(eid),r.attr(eid,"hvac_action")
        if state in ("auto","cool","heat","dry","fan_only"):
            if action in actions:
                text=actions[action]
                target=r.attr(eid,"temperature")
                if state in ("auto","cool","heat") and valid(target,16,30):
                    text+="（"+fmt(target,"℃",16,30)+"）"
                lines.append(n+"："+text)
            elif action not in ("idle","off"):
                unknown.append(n)
        elif state!="off":
            unknown.append(n)
    bath=[]
    for k,n in (("heat","暖风"),("vent","换气"),("blow","吹风")):
        state=r.state(A["b"][k])
        if state=="on":
            bath.append(n)
        elif state!="off":
            unknown.append("浴霸"+n)
    state=r.state(A["b"]["sterilize"])
    if state=="杀菌进行中":
        bath.append("杀菌")
    elif state not in ("Idle","杀菌完成"):
        unknown.append("浴霸杀菌")
    if bath:
        lines.append("浴霸："+"、".join(bath)+"运行中")
    f=r.state(A["f"]["main"])
    if f=="on":
        lines.append("餐厅风扇：运行中")
    elif f!="off":
        unknown.append("餐厅风扇")
    a=A["a"]
    speed=r.state(a["speed"])
    ft,mt=(timestamp(r.state(a[k])) for k in ("final","moving"))
    fv,mv=(r.attr(a[k],"当前位置（事件上报用）") for k in ("final","moving"))
    fvalid=ft is not None and r.attr(a["final"],"event_type")=="最终位置上报" and valid(fv,0,100)
    mvalid=mt is not None and r.attr(a["moving"],"event_type")=="位置上报" and valid(mv,0,100)
    usem=mvalid and (not fvalid or mt>ft)
    if (r.state(a["main"]) not in ("open","closed","opening","closing","stopped")
            or r.state(a["fault"])!="无故障" or not valid(speed,0,1000000) or not (fvalid or mvalid)):
        unknown.append("晾衣机升降")
    elif float(speed)>0:
        direction="升降中"
        if usem and fvalid and float(mv)!=float(fv):
            direction="下降中" if float(mv)>float(fv) else "上升中"
        lines.append("晾衣机："+direction)
    elif usem:
        unknown.append("晾衣机升降")
    p=r.state(A["p"]["main"])
    if p=="净水中":
        lines.append("净水器：制水中")
    elif p!="待机中":
        unknown.append("净水器")
    return lines,unknown

def overview(d,r,remaining,*,member_lines=None):
    from .safety import alert_items
    # Preserve partial climate coverage and distinguish independent metrics.
    env=[]
    for k,label in (("temp","温度"),("hum","湿度")):
        text=envstats(d,r,k,"avg").removesuffix("。")
        full=str(len(d["climate"]))+"个有效监测区域平均"+label+"："
        env.append("平均"+label+"："+text[len(full):] if text.startswith(full) else text)
    lights=light_summary(d,r).replace("组灯光均已关闭。","组灯具均已关闭")
    if lights.endswith("。"):
        lights=lights[:-1]
    sections=[("👨‍👩‍👧‍👦 家庭成员（Wi-Fi）",_overview_family(d,r) if member_lines is None else member_lines),
              ("🔒 入户门锁",_overview_lock(d,r)),
              ("🪟 开合状态",_overview_access(d,r)),
              ("💡 灯光",[lights])]
    active,unknown=_overview_apps(d,r,remaining)
    if active:
        sections.append(("🤖 家电",[*active,*(
            ["无法确认："+"、".join(unknown)] if unknown else [])]))
    sections.append(("🌡️ 室内环境",env))
    a,u=alert_items(d,r,"all")
    # No confirmed activity means no appliance section, not proof of inactivity.
    # Keep unknown operational states visible in safety instead.
    if not active:
        u=list(dict.fromkeys([*u,*unknown]))
    if a or u:
        sections.append(("🛡️ 安全及异常",[*a,*(["无法确认："+"、".join(u)] if u else [])]))
    return "全屋概况\n\n"+"\n\n".join("\n".join([heading,*lines]) for heading,lines in sections)
