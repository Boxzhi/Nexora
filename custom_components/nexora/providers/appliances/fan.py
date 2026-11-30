"""Native fan queries; lamp power is independent of fan motor state."""
from .readings import BAD,unavailable,sw,enum
from ...core.quality import DataQuality

MODES={x:x for x in ("直吹风","自然风","循环风","睡眠")}

def evaluate(name,q,r):
    if q=="light":
        return r.finish(f"{name}照明：{sw(r.state('light'))}。")
    s=r.state("main")
    if s not in {"on","off"}:
        r.limit("fan_state_unknown",DataQuality.UNAVAILABLE if s=="unavailable" else DataQuality.UNKNOWN)
        return r.finish(f"{name}：{unavailable(s)}。")
    if s=="off":
        if q!="status":
            r.limit("fan_off")
        else:
            r.derived("status","off")
        return r.finish(name+"已关闭"+("，无当前运行参数" if q!="status" else "")+"。")
    if q=="status":
        r.derived("status","on")
        speed=r.measure("main","%",0,100,attribute="percentage",metric="speed")
        mode=enum(r.attr("main","preset_mode"),MODES)
        return r.finish(f"{name}已开启，风速{speed}，模式{mode}。")
    if q=="speed":
        return r.finish(f"{name}风速：{r.measure('main','%',0,100,attribute='percentage',metric='speed')}。")
    if q=="mode":
        return r.finish(f"{name}运行模式：{enum(r.attr('main','preset_mode'),MODES)}。")
    if q=="natural":
        mode=r.attr("main","preset_mode")
        if mode=="自然风":
            v=r.state("natural")
            text=v if v not in BAD else "数据不可用"
        elif isinstance(mode,str) and mode in {"直吹风","循环风","睡眠"}:
            r.limit("not_natural_mode")
            text="未处于自然风模式"
        else:
            r.limit("natural_mode_unknown",DataQuality.UNKNOWN)
            text="数据不可用"
        return r.finish(f"{name}自然风场景：{text}。")
    raise ValueError("Unsupported fan metric")
