"""Washer native calculations, preserving the verified legacy contract."""
from .readings import BAD,numeric,unavailable,sw,enum
from ...core.quality import DataQuality

COMPLETE=frozenset(("结束","洗衣程序运行完烘干结束","洗衣程序运行完抖散结束"))
ACTIVE=frozenset(("称重","重量提示","洗涤进水","洗涤加热","洗涤","洗涤排水","中间脱水",
    "漂洗进水","漂洗","漂洗排水","最终脱水","烘干","冷却","洗衣程序运行完抖散中",
    "洗衣程序运行完烘干中","护理中","预洗进水","预洗","预洗加热","预洗排水","风干"))
CUMULATIVE={"totalwater":("设备报告累计用水","升"),"totalenergy":("设备报告累计用电","度"),
            "cycles":("设备报告累计洗涤周期","次")}
PARAMETERS={"temp":("设定洗涤水温","℃"),"spin":("设定脱水转速","转/分钟"),
            "rinse":("剩余漂洗","次"),"water":("本次周期用水","升"),"energy":("本次周期用电","度")}
CYCLE_STATES=frozenset(("正在运行","已暂停","已完成"))
TIMED_STATES=frozenset(("正在运行","已暂停","预约等待"))
PROGRAM_STATES=TIMED_STATES|{"已完成"}

def classify(phase,cycle,mode):
    abnormal=any(x in phase for x in ("故障","异常","报警","错误"))
    if abnormal:
        return "异常："+phase,True
    if phase in COMPLETE:
        return "已完成",False
    if phase=="预约运行中":
        return "预约等待",False
    if phase in ACTIVE and cycle=="on" and mode in {"暂停","启动"}:
        return ("已暂停" if mode=="暂停" else "正在运行"),False
    if phase=="待机/未启动" and cycle=="off":
        return "待机",False
    return "状态待同步，暂无法确认",False

def evaluate(name,q,r):
    # Lifetime totals are independent of power/cycle state.
    if q in CUMULATIVE:
        label,unit=CUMULATIVE[q]
        return r.finish(f"{name}{label}：{r.measure(q,unit)}。")
    power=r.state("power")
    if power not in {"on","off"}:
        r.limit("power_unknown",DataQuality.UNAVAILABLE if power=="unavailable" else DataQuality.UNKNOWN)
        return r.finish(f"{name}：{unavailable(power)}，暂无法确认。")
    if power=="off":
        if q not in {"status","power"}:
            r.limit("power_off")
        else:
            r.derived(q,"off")
        return r.finish(name+"已关机"+("，无法确认当前数据" if q not in {"status","power"} else "")+"。")
    if q=="power":
        r.derived(q,"on")
        return r.finish(name+"已开机。")
    phase,cycle,mode=r.state("phase"),r.state("cycle"),r.state("mode")
    status,abnormal=classify(phase,cycle,mode)
    if status=="状态待同步，暂无法确认":
        r.derived("cycle_status",None,DataQuality.UNKNOWN)
    else:
        r.derived("cycle_status",status)
    if q=="status":
        program=r.state("program")
        return r.finish(name+status+("，程序："+program if status in PROGRAM_STATES and program not in BAD else "")+"。")
    if q=="program":
        p=r.state("program")
        return r.finish(name+("当前选定程序" if status=="待机" else "设备报告程序")+"："+(p if p not in BAD else unavailable(p))+"。")
    if q=="phase":
        return r.finish(name+"洗涤阶段："+(phase if phase not in BAD else unavailable(phase))+"。")
    if q=="remaining":
        suffix=""
        if status in TIMED_STATES:
            h,m=numeric(r.state("hh")),numeric(r.state("mm"))
            valid=h is not None and m is not None and 0<=h<=255 and 0<=m<60 and h.is_integer() and m.is_integer()
            if valid:
                mins=int(h)*60+int(m)
                r.derived(q,mins,unit="分钟")
                value=str(mins)+"分钟"
            else:
                r.limit("invalid_remaining",DataQuality.INVALID)
                value="数据不可用"
            suffix="，"+("预约剩余时间" if status=="预约等待" else "设备报告剩余时间")+"："+value
        else:
            r.limit("cycle_not_timed")
        return r.finish(name+status+suffix+"。")
    if q in {"door","lock","child"}:
        label,on,off={"door":("筒门","打开","关闭"),"lock":("筒门锁","已锁定","未锁定"),
                      "child":("童锁","已开启","已关闭")}[q]
        return r.finish(f"{name}{label}：{sw(r.state(q),on,off)}。")
    if q=="fault":
        msg=r.state("message")
        return r.finish(name+("异常阶段："+phase+"；" if abnormal else "")+"设备提示："+
            ("无当前提示（不代表完整故障诊断）" if msg=="无" else unavailable(msg) if msg in BAD else msg)+"。")
    if q in {"detergent","softener"}:
        return r.finish(name+("洗涤剂" if q=="detergent" else "柔顺剂")+"余量："+enum(r.state(q),{"有":"有","无":"已用完"})+"。")
    if q in PARAMETERS:
        if q in {"water","energy","rinse"} and status not in CYCLE_STATES:
            r.limit("cycle_data_not_current")
            return r.finish(name+status+"，无法确认本次周期数据。")
        label,unit=PARAMETERS[q]
        if q=="temp" and r.state(q)=="0":
            r.derived("heating_setting","none")
            value="未加热设置"
        else:
            value=r.measure(q,unit)
        return r.finish(f"{name}{label}：{value}。")
    raise ValueError("Unsupported washer metric")
