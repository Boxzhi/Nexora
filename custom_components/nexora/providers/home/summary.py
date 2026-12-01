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
