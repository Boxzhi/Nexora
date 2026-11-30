"""Native bathroom heater calculations with independent function gating."""
from .readings import BAD,numeric,number,unavailable,sw,enum
from ...core.quality import DataQuality

LABELS={"light":"照明","heat":"暖风","vent":"换气","blow":"吹风"}
MODES=frozenset(("待机","干燥","除雾（恒温除雾）","快速除雾","杀菌","其它模式"))
STERILE={"Idle":"待机","杀菌进行中":"杀菌进行中","杀菌完成":"杀菌完成"}

def evaluate(name,q,r):
    if q=="status":
        text="，".join(label+sw(r.state(role)) for role,label in LABELS.items())
        return r.finish(name+"："+text+"。")
    if q in LABELS:
        return r.finish(f"{name}{LABELS[q]}：{sw(r.state(q))}。")
    if q in {"heatlevel","ventlevel","blowlevel"}:
        role=q[:-5]
        state=r.state(role)
        value=r.state(q) if state=="on" else None
        if state=="off":
            r.limit(role+"_off")
            text="未运行"
        elif state=="on" and value not in BAD:
            text=value
        else:
            r.limit("level_unavailable",DataQuality.UNAVAILABLE)
            text="数据不可用"
        return r.finish(f"{name}{LABELS[role]}档位：{text}。")
    if q=="temp":
        raw=r.state("temp")
        if number(raw,-30,80) is not None:
            text=r.measure("temp","℃",-30,80)
        elif r.state("main") in {"auto","off"}:
            text=r.measure("main","℃",-30,80,attribute="current_temperature",metric="temp")
            r.note("temperature_fallback")
        else:
            r.limit("temperature_unavailable",DataQuality.UNAVAILABLE)
            text="数据不可用"
        if numeric(raw) is None:
            text+="（非独立实时室温）"
            r.note("not_independent_room_temperature")
        return r.finish(f"{name}设备报告温度：{text}。")
    if q=="target":
        state=r.state("heat")
        if state=="on":
            text=r.measure("target","℃",25,45)
        elif state=="off":
            r.limit("heat_off")
            text="暖风未开启"
        else:
            r.limit("heat_state_unknown",DataQuality.UNKNOWN)
            text="数据不可用"
        return r.finish(f"{name}取暖设定温度：{text}。")
    if q=="mode":
        text=r.attr("main","preset_mode") if r.state("main") in {"auto","off"} else None
        if not isinstance(text,str) or text not in MODES:
            r.limit("preset_unavailable",DataQuality.UNKNOWN)
            text="数据不可用"
        return r.finish(f"{name}设备报告模式：{text}。")
    if q=="fault":
        state=r.state("fault")
        return r.finish(f"{name}故障："+("设备未报告故障" if state=="No Faults" else unavailable(state) if state in BAD else state)+"。")
    if q=="sterilize":
        return r.finish(f"{name}杀菌状态：{enum(r.state(q),STERILE)}。")
    if q=="steriletime":
        state=r.state("sterilize")
        if state=="杀菌进行中":
            text=r.measure(q,"分钟")
        elif state in {"Idle","杀菌完成"}:
            r.limit("sterilization_inactive")
            text="当前未在杀菌"
        else:
            r.limit("sterilization_unknown",DataQuality.UNKNOWN)
            text="数据不可用"
        return r.finish(f"{name}杀菌剩余时间：{text}。")
    if q in {"lightremain","heatremain"}:
        state=r.state("lighttimer" if q=="lightremain" else "heattimer")
        raw=numeric(r.state(q)) if state=="on" else None
        if state=="on" and raw is not None and raw>=0:
            text=r.measure(q,"分钟")+"后关闭（设备报告）"
        elif state=="off":
            r.limit("timer_disabled")
            text="未启用"
        else:
            r.limit("timer_data_unavailable",DataQuality.UNKNOWN)
            text="数据不可用"
        return r.finish(name+("照明" if q=="lightremain" else "浴霸")+"延时关闭："+text+"。")
    raise ValueError("Unsupported bathroom heater metric")
