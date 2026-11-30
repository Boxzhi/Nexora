"""Native purifier calculations, without inferring water safety from TDS."""
from .readings import numeric,number,sw,enum
from ...core.quality import DataQuality

STATUS={"待机中":"待机中","净水中":"净水中"}
MODES={x:x for x in ("默认","水质优先","节水优先")}

def evaluate(name,q,r):
    if q=="status":
        return r.finish(f"{name}：{enum(r.state('main'),STATUS)}。")
    if q=="fault":
        f,b=r.state("fault"),r.state("bits")
        fn,bn=numeric(f),numeric(b)
        if fn==0 and bn==0:
            r.derived("fault",False)
            text="设备未报告故障"
        elif (fn is not None and fn!=0) or (bn is not None and bn!=0):
            r.derived("fault",True)
            text=f"设备报告异常（故障值：{f}，故障位：{b}）"
        else:
            r.limit("fault_evidence_incomplete",DataQuality.UNKNOWN)
            text="数据不可用"
        return r.finish(f"{name}故障：{text}。")
    if q=="filters":
        ppc,ro=r.measure("ppc","%",0,100),r.measure("ro","%",0,100)
        return r.finish(f"{name}PPC滤芯剩余{ppc}，RO滤芯剩余{ro}。")
    if q in {"ppc","ro"}:
        return r.finish(f"{name}{q.upper()}滤芯剩余：{r.measure(q,'%',0,100)}。")
    if q=="days":
        ppc,ro=r.measure("ppcd","天"),r.measure("rod","天")
        return r.finish(f"{name}设备估计PPC滤芯剩余{ppc}，RO滤芯剩余{ro}。")
    if q=="replace":
        parts=[]
        for role in ("ppc","ro"):
            n=number(r.state(role),0,100)
            r.derived(role+"_replacement",n<15 if n is not None else None,
                      DataQuality.VALID if n is not None else DataQuality.UNKNOWN)
            text=("寿命低于15%，建议更换" if n is not None and n<15 else
                  "当前未达更换提醒阈值" if n is not None else "寿命数据不可用")
            parts.append(role.upper()+"滤芯"+text)
        return r.finish(name+"："+"；".join(parts)+"。")
    if q=="tds":
        r.note("tds_not_water_safety")
        return r.finish(f"{name}设备报告出水TDS：{r.measure(q)}（TDS不能单独判断饮水安全）。")
    if q=="temp":
        return r.finish(f"{name}设备报告水温：{r.measure(q,'℃',0,100)}。")
    if q in {"volume","duration"}:
        label,unit=("最近上报制水量","毫升") if q=="volume" else ("最近上报制水时间","秒")
        r.note("last_reported_measurement")
        return r.finish(f"{name}{label}：{r.measure(q,unit)}。")
    if q=="holiday":
        return r.finish(f"{name}假期模式：{sw(r.state(q))}。")
    if q=="mode":
        return r.finish(f"{name}出水模式：{enum(r.state(q),MODES)}。")
    raise ValueError("Unsupported purifier metric")
