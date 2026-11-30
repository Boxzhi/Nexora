"""Native airer event precedence and movement/limit calculations."""
from datetime import datetime
from .readings import BAD,numeric,number,unavailable,sw
from ...core.quality import DataQuality

POS_ATTR="当前位置（事件上报用）"
VALID_MAIN=frozenset(("open","closed","opening","closing","stopped"))

def event_timestamp(value):
    """HA events report ISO timestamps. Do not use state update time instead."""
    if not isinstance(value,str):
        return None
    try:
        return datetime.fromisoformat(value).timestamp()
    except (ValueError,OverflowError,OSError):
        return None

def position(r,role,expected):
    stamp=event_timestamp(r.state(role))
    event=r.attr(role,"event_type")
    value=number(r.attr(role,POS_ATTR),0,100)
    if stamp is None or event!=expected or value is None:
        return None,None
    return value,stamp

def evaluate(name,q,r):
    if q=="light":
        return r.finish(f"{name}照明：{sw(r.state('light'))}。")
    if q=="fault":
        fault=r.state("fault")
        return r.finish(name+"故障："+("设备未报告故障" if fault=="无故障" else unavailable(fault) if fault in BAD else fault.strip())+"。")
    main=r.state("main")
    if main not in VALID_MAIN:
        r.limit("airer_state_unknown",DataQuality.UNAVAILABLE if main=="unavailable" else DataQuality.UNKNOWN)
        return r.finish(f"{name}：{unavailable(main)}，暂无法确认。")
    u,l=number(r.state("upper"),0,49),number(r.state("lower"),51,100)
    limits=u is not None and l is not None
    if q=="limits":
        if limits:
            r.derived("upper",u,unit="%")
            r.derived("lower",l,unit="%")
            text=f"上限位{u}%，下限位{l}%"
        else:
            r.limit("invalid_limits",DataQuality.INVALID)
            text="数据不可用"
        return r.finish(f"{name}行程限位：{text}。")
    final,ft=position(r,"final","最终位置上报")
    moving,mt=position(r,"moving","位置上报")
    usem=mt is not None and (ft is None or mt>ft)
    pos=moving if usem else final
    if pos is None:
        r.derived("position",None,DataQuality.UNKNOWN)
    else:
        r.derived("position",pos,unit="%")
        r.note("last_reported_position")
    if q=="position":
        return r.finish(name+(f"最近上报位置：{pos}%" if pos is not None else "当前位置暂无法确认")+"。")
    if q!="status":
        raise ValueError("Unsupported airer metric")
    speed=numeric(r.state("speed"))
    fault=r.state("fault")
    if fault not in BAD and fault!="无故障":
        r.note("reported_fault")
        text=f"报告故障：{fault.strip()}，无法确认正常升降。"
    elif pos is None:
        r.limit("position_unknown",DataQuality.UNKNOWN)
        text="当前位置暂无法确认。"
    elif speed is not None and speed>0:
        direction=("正在下降" if usem and final is not None and moving>final else
                   "正在上升" if usem and final is not None and moving<final else "正在移动")
        r.derived("movement",direction)
        text=f"{direction}，最近上报位置{pos}%。"
    elif speed is None or speed<0 or usem:
        r.limit("stop_not_confirmed",DataQuality.UNKNOWN)
        text=f"最近上报位置{pos}%，停止状态暂无法确认。"
    elif limits and pos==u:
        r.derived("movement","upper_limit")
        text=f"已升至设置的上限位（{pos}%），电机已停止。"
    elif limits and pos==l:
        r.derived("movement","lower_limit")
        text=f"已降至设置的下限位（{pos}%），电机已停止。"
    else:
        r.derived("movement","stopped")
        text=f"已停止，最近上报位置{pos}%。"
    return r.finish(name+text)
