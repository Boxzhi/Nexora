"""Native air conditioner calculations for individual and aggregate queries."""
from .readings import unavailable,enum
from .result import Evaluation
from ...core.quality import DataQuality

MODES={"auto":"自动","cool":"制冷","heat":"制热","dry":"除湿","fan_only":"送风"}
FAN={"silent":"静音","low":"低速","medium":"中速","high":"高速","full":"全速","auto":"自动"}
ACTION={"off":"停止","idle":"待机","cooling":"正在制冷","heating":"正在制热",
        "drying":"正在除湿","fan":"正在送风","defrosting":"除霜中"}
SWING={"off":"关闭","vertical":"上下","horizontal":"左右","both":"上下左右"}
PRESET={"none":"普通","comfort":"舒适","eco":"节能","boost":"强劲","sleep":"睡眠","away":"离家"}

def evaluate(name,q,r):
    state=r.state("main")
    if state not in MODES and state!="off":
        r.limit("hvac_state_unknown",DataQuality.UNAVAILABLE if state=="unavailable" else DataQuality.UNKNOWN)
        return r.finish(f"{name}：{unavailable(state)}。")
    if q=="temp":
        value=r.measure("main","℃",-50,80,attribute="current_temperature",metric="temp")
        if state=="off":
            r.note("off_temperature_may_be_stale")
        return r.finish(f"{name}设备报告室温：{value}"+("（空调已关闭，读数可能未实时刷新）" if state=="off" else "")+"。")
    if state=="off":
        if q!="status":
            r.limit("hvac_off")
        else:
            r.derived("status","off")
        return r.finish(name+"已关闭"+("，无当前运行参数" if q!="status" else "")+"。")
    if q=="status":
        r.derived("status",state)
        temp=r.measure("main","℃",16,30,attribute="temperature",metric="target")
        fan=enum(r.attr("main","fan_mode"),FAN)
        return r.finish(f"{name}已开启，{MODES[state]}模式，设定温度{temp}，风速{fan}。")
    if q=="mode":
        return r.finish(f"{name}运行模式：{MODES[state]}。")
    if q=="target":
        return r.finish(f"{name}设定温度：{r.measure('main','℃',16,30,attribute='temperature',metric='target')}。")
    spec={"action":("实际运行状态","hvac_action",ACTION),"fan":("风速","fan_mode",FAN),
          "swing":("扫风","swing_mode",SWING),"preset":("预设模式","preset_mode",PRESET)}
    if q in spec:
        label,attr,choices=spec[q]
        return r.finish(f"{name}{label}：{enum(r.attr('main',attr),choices)}。")
    raise ValueError("Unsupported AC metric")

def aggregate(q,members,report):
    """Exactly two legacy AC members; keep distinct source identities."""
    if len(members)!=2 or len({r.target for _,r in members})!=2:
        raise ValueError("Invalid AC aggregate")
    if q=="count":
        count,unknown=0,0
        children=[]
        for _,r in members:
            s=r.state("main")
            count+=s in MODES
            unknown+=s not in MODES and s!="off"
            children.append(r.finish("state evidence"))
        report.derived("count",count,DataQuality.PARTIAL if unknown else DataQuality.VALID,"台")
        report.derived("unknown_count",unknown,unit="台")
        if unknown:
            report.note("ac_count_partial")
        own=report.finish(f"家里已确认开启的空调有{count}台"+(f"，另有{unknown}台状态无法确认" if unknown else "")+"。")
        return Evaluation(own.speech,own.observations+tuple(o for c in children for o in c.observations),
                          own.limitations)
    if q not in {"status","temp","target"}:
        raise ValueError("Unsupported AC aggregate")
    children=[evaluate(n,q,r) for n,r in members]
    return Evaluation("".join(c.speech for c in children),
        tuple(o for c in children for o in c.observations),
        tuple(l for c in children for l in c.limitations))
