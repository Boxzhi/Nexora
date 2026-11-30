"""Chinese compatibility renderer, driven by typed native facts."""
from ...core.quality import QueryStatus,DataQuality

def render(result,name_for):
    if result.status!=QueryStatus.COMPLETED:
        return "未识别到指定灯具或查询范围。" if result.status==QueryStatus.NOT_CONFIGURED else "本地灯光查询暂时失败。"
    request=result.request
    name=name_for(request.target)
    metric=request.metric
    facts={o.metric:o for o in result.observations if o.target==request.target}
    if metric in {"single_state","brightness","temperature"}:
        state=facts["state"]
        if state.quality==DataQuality.UNAVAILABLE:
            return name+"当前不可用，暂时无法确认。"
        if state.quality!=DataQuality.VALID:
            return name+"当前状态未知，暂时无法确认。"
        if metric=="single_state":
            return name+"当前已"+("开启" if state.value=="on" else "关闭")+"。"
        attr="亮度" if metric=="brightness" else "色温"
        value=facts[metric]
        code=next((l.code for l in result.limitations if l.metric==metric),None)
        if code=="support_unknown":
            return name+"的"+attr+"调节能力暂时无法确认。"
        if code=="unsupported":
            return name+"不支持"+attr+"调节。"
        if code=="off":
            return name+"当前已关闭，无法获取实时"+attr+"。"
        if code=="not_color_temp_mode":
            return name+"当前未处于色温模式，无法获取实时色温。"
        if value.quality!=DataQuality.VALID:
            return name+"当前"+attr+"数据不可用。"
        return name+"当前"+attr+"为"+str(value.value)+("%。" if metric=="brightness" else " K。")
    total=facts["total"].value
    if metric=="total":
        return f"{name}共有{total}组灯具。"
    groups={k:tuple(name_for(t) for t in facts[k+"_members"].value)
            for k in ("on","off","unavailable","unknown")}
    on,off,offline,unknown=(len(groups[k]) for k in ("on","off","unavailable","unknown"))
    missing=offline+unknown
    def names(k):
        return "、".join(groups[k])
    if metric=="list_on":
        text=(f"{name}当前有{on}组灯具开启：{names('on')}。" if on else
              f"{name}{total}组灯具均已关闭。" if not missing else f"{name}暂未检测到开启的灯具。")
    elif metric=="list_off":
        text=(f"{name}当前有{off}组灯具关闭：{names('off')}。" if off else
              f"{name}{total}组灯具均已开启。" if not missing else f"{name}暂未检测到关闭的灯具。")
    elif metric in {"count_on","count_off"}:
        text=f"{name}当前有{on if metric=='count_on' else off}组灯具{'开启' if metric=='count_on' else '关闭'}。"
    elif metric in {"all_on","all_off"}:
        verb,opposite,key,count=("开启","关闭","off",off) if metric=="all_on" else ("关闭","开启","on",on)
        val=facts[metric].value
        text=(f"没有，{name}还有{count}组灯具{opposite}：{names(key)}。" if val is False else
              f"暂时无法确认{name}灯具是否全部{verb}。" if val is None else
              f"是的，{name}{total}组灯具均已{verb}。")
    elif metric=="offline":
        text=(f"{name}有{offline}组灯具不可用：{names('unavailable')}。" if offline else
              f"{name}暂未检测到不可用灯具。")
    elif metric=="abnormal":
        text=f"{name}有{missing}组灯具状态异常。" if missing else f"{name}所有灯具状态正常。"
    else:
        raise ValueError("Unexpected light metric")
    if metric!="offline" and offline:
        text+=f"另有{offline}组灯具不可用：{names('unavailable')}。"
    if unknown:
        text+=f"另有{unknown}组灯具状态未知：{names('unknown')}。"
    return text
