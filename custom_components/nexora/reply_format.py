"""Shared plain-text presentation; no facts, thresholds or device inference."""
import re

COVERAGE_NOTE="仅反映当前可用的已绑定数据；未配置或不可用的项目不代表正常。"

_BRACKETS={"（":"）","(":")","[":"]","【":"】","{":"}"}
_CLOSERS=frozenset(_BRACKETS.values())

def split_clauses(value,separators="；;"):
    """Split only top-level delimiters, or reject an unfamiliar structure."""
    if not isinstance(value,str) or not value.strip() or "\n" in value:
        return None
    stack=[]
    parts=[]
    start=0
    for i,ch in enumerate(value):
        if ch in _BRACKETS:
            stack.append(_BRACKETS[ch])
        elif ch in _CLOSERS:
            if not stack or stack.pop()!=ch:
                return None
        elif ch in separators and not stack:
            part=value[start:i].strip()
            if not part:
                return None
            parts.append(part)
            start=i+1
    final=value[start:].strip()
    if stack or not final:
        return None
    return tuple(parts+[final])

def reflow_clauses(value,accept,separators="；;"):
    """Reflow only when every clause satisfies the same explicit contract."""
    parts=split_clauses(value,separators)
    if not parts or len(parts)<2 or not all(accept(p) for p in parts):
        return value
    return "\n".join(parts)

def render_lines(lines,empty="没有可用的查询结果。"):
    # Keep intentional blank lines and do not globally deduplicate.
    rows=list(lines)
    return "\n".join(rows) if rows else empty

def render_section(title,lines):
    return title+"\n\n"+render_lines(lines)

def format_known(key,value):
    """Dispatch verified multi-field contracts; unrecognized speech is unchanged."""
    if (key.family,key.target)==("utility","all") and key.metric in {"balances","debts","low","updates"}:
        from .utility_response import format_aggregate
        return format_aggregate(key.metric,value)
    if (key.family,key.target)==("appliance","ac") and key.metric in {"status","temp","target"}:
        m=re.fullmatch(r"(主卧空调[^。\n]+。)(次卧空调[^。\n]+。)",value)
        if m:
            return "\n".join(m.groups())
    if key.family=="home" and key.metric in {"lux","lux_all","lux_max","lux_min"}:
        from .home_response import format_home, format_lux
        if key.target=="all" and key.metric=="lux_all":
            value=format_home(key.metric,value)
        return format_lux(key.metric,value)
    if key.family=="home" and key.target=="all" and key.metric in {"env","family","presence_all","water_all","batteries","battery_low","curtains"}:
        from .home_response import format_home
        return format_home(key.metric,value)
    if (key.family,key.target,key.metric)==("home","all","overview"):
        from .home_response import format_overview
        return format_overview(value)
    return value


# RC.2 final Native presentation. Work only on exact registered reply
# contracts after execution and quality classification. Never change source
# observations, decisions, evidence, fallback speech or menu navigation.
_ACCOUNT_AMOUNT=r"(?:-?\d+(?:\.\d+)?元|数据不可用)"
_DEBT=r"(?:当前无欠费(?:（按余额判断）)?|欠费\d+(?:\.\d+)?元|欠费情况暂无法确认)"
_LOW_HINTS={"余额正常":"","低于50元，建议适时充值":"（余额不足）",
            "低于25元，建议尽快充值":"（余额过低，请尽快充值）",
            "暂无法判断":"（余额不足情况暂无法判断）"}

def _account_line(name,amount,debt,hint=None):
    if not re.fullmatch(_ACCOUNT_AMOUNT,amount) or not re.fullmatch(_DEBT,debt):
        return None
    if hint is not None and hint not in _LOW_HINTS:
        return None
    # Explicit arrears wins over the balance for the overview only.
    # If balance itself is unavailable, retain that limitation.
    if re.fullmatch(r"欠费\d+(?:\.\d+)?元",debt):
        return name+"欠费："+debt[2:]+("（余额暂不可用）" if amount=="数据不可用" else "")
    if debt.startswith("当前无欠费"):
        # Do not compress contradictory snapshots or negative balances
        # into a normal assertion. Preserve the original evidence instead.
        if amount.startswith("-") and float(amount[:-1])<0:
            return None
        if amount=="数据不可用":
            return name+"余额暂不可用；当前无欠费"
        return name+"余额："+amount+_LOW_HINTS.get(hint,"")
    return (name+"余额"+("暂不可用" if amount=="数据不可用" else "："+amount)
            +"；欠费情况暂无法确认"+_LOW_HINTS.get(hint,""))

def _account_overview(value,ids):
    groups=(
        {"utility.summary.primary.balances","utility.summary.primary.debts","utility.summary.primary.low"},
        {"utility.summary.all.balances_all","utility.summary.all.debts_all","utility.summary.all.low_all"},
    )
    if ids not in groups:
        return value
    sections=value.split("\n\n")
    if len(sections)<2 or not sections[0].endswith(" · 账户概况"):
        return value
    result=[]
    seen=set()
    for section in sections[1:]:
        m=re.fullmatch(r"([^：；。\n]{0,60}(?:电费|燃气费|水费))："+r"("+_ACCOUNT_AMOUNT+r")\n("+_DEBT+r")；([^\n]+)",section)
        if not m or m[1] in seen:
            return value
        row=_account_line(*m.groups())
        if row is None:
            return value
        seen.add(m[1])
        result.append(row)
    if not result:
        return value
    heading=sections[0].removesuffix(" · 账户概况")
    heading+=("概况" if heading.endswith("账户") else "账户概况")
    return render_section(heading,result)

def _single_account(value,ids):
    configs=[
        ({"utility.water.balance","utility.water.debt"},"抚州公用水务","抚州公用水务账户余额","水费"),
        ({"utility.gas.basic.balance","utility.gas.basic.debt"},"华润燃气","华润燃气账户余额","燃气费"),
    ]
    for p in ("j","l"):
        prefix="utility.electric."+p+".basic."
        if ids=={prefix+"balance",prefix+"debt",prefix+"update"}:
            m=re.fullmatch(r"([^：；。\n]{1,60}) · 账户余额\n\n\1电费余额：("+_ACCOUNT_AMOUNT+r")。\n\1电费：("+_DEBT+r")。\n\1电费余额记录更新时间：([^\n]+)。",value)
            if not m:
                return value
            row=_account_line(m[1]+"电费",m[2],m[3])
            return render_section(m[1]+"电费",[row,"更新时间："+m[4]]) if row else value
    for expected,owner,label,name in configs:
        if ids==expected:
            m=re.fullmatch(re.escape(name)+r" · 账户余额\n\n"+re.escape(label)+r"：("+_ACCOUNT_AMOUNT+r")。\n"+re.escape(owner)+r"：("+_DEBT+r")。",value)
            if m:
                row=_account_line(name,m[1],m[2])
                return row+"。" if row else value
    return value

def _utility_style(value,ids):
    value=_account_overview(value,ids)
    value=_single_account(value,ids)
    # Two identical missing monthly/annual metrics for one exact owner
    # and period can share a single status. Mixed values are never folded.
    if len(ids)==2:
        head,sep,body=value.partition("\n\n")
        pattern=(r"([^：；。\n]{1,70}?)(\d{4}年(?:\d{1,2}月)?)"
                 r"(?:账单累计|账单)?(用电量|用水量|用气量)："
                 r"(暂无该月正式账单|暂无该月账单数据|暂无有效账单数据)。\n"
                 r"\1\2(?:账单累计|账单)?(电费|水费|燃气费)：\4。")
        m=re.fullmatch(pattern,body) if sep else None
        if m and (m[3],m[5]) in {("用电量","电费"),("用水量","水费"),("用气量","燃气费")}:
            value=render_section(m[1]+" · "+m[2]+"账单",[m[4]])
    value=re.sub(r"范围内缺少0(月|个?月|天)(?=[；。])",lambda m:"该区间记录完整",value)
    value=re.sub(r"(?<=用电量：)数据尚未获取（最新记录：(\d{4}-\d{2}-\d{2})）",
                 r"暂无当日数据（最新记录：\1）",value)
    value=re.sub(r"(?<=度)（数据所属日期：(\d{4}-\d{2}-\d{2})）",r"（记录日期：\1）",value)
    return value

def _lights_style(value,ids):
    # All-on/off summaries are safe to shorten only when the opposite
    # zero count, total, complete names and no unavailable lights agree.
    if any(i.endswith(".total") for i in ids) and any(i.endswith(".list_on") for i in ids) and any(i.endswith(".list_off") for i in ids):
        head,sep,body=value.partition("\n\n")
        if sep:
            m=re.fullmatch(r"灯具总数：(\d+)组\n已开启：0组\n已关闭：\1组(?:（([^（）\n]+)）|\n\n已关闭灯具：\n([^。]+?)\n)\n离线检查：暂未检测到不可用灯具。",body)
            if m:
                names=re.split(r"[、\n]",m[2] or m[3])
                if len(names)==int(m[1]) and len(set(names))==len(names) and all(names):
                    return render_section(head,[m[1]+"组灯具均已关闭","未发现不可用灯具"])
    value=value.replace("灯光异常：暂未检测到不可用灯具，所有灯具状态正常。","灯具状态正常，未发现不可用灯具。")
    value=value.replace("离线检查：暂未检测到不可用灯具。","未发现不可用灯具。")
    value=re.sub(r"(?m)^状态：已关闭。\n实时(亮度、色温|亮度|色温)：灯具已关闭，无法获取。$",
                 r"已关闭\n实时\1暂不可用",value)
    return value

def _family_lines(value):
    suffix="。Wi-Fi仅供在家判断参考。"
    if not value.startswith("家庭Wi-Fi：") or not value.endswith(suffix):
        return value
    parts=split_clauses(value[len("家庭Wi-Fi："):-len(suffix)].replace("\n","；"))
    if not parts or len(parts)<2:
        return value
    a=re.fullmatch(r"(\d+)位成员的设备已连接(?:：([^；。]+))?",parts[0])
    b=re.fullmatch(r"(\d+)位未连接(?:：([^；。]+))?",parts[1])
    if not a or not b:
        return value
    def item(label,m):
        n=int(m[1])
        names=m[2]
        if (names is None)!=(n==0) or (names and len(names.split("、"))!=n):
            return None
        return label+"："+(names+"（"+str(n)+"人）" if names else "无")
    on,off=item("Wi-Fi 已连接",a),item("未连接",b)
    if on is None or off is None:
        return value
    if not all(re.fullmatch(r"(?:状态无法确认|未配置)：[^；。]+",p) for p in parts[2:]):
        return value
    return "\n".join((on,off,*parts[2:],"Wi-Fi仅供在家判断参考。"))

def _home_style(value,ids):
    # Format the known family paragraph whether standalone or in overview.
    value=re.sub(r"家庭Wi-Fi：[^\n。]+(?:\n[^\n。]+)*。(?:\n)?Wi-Fi仅供在家判断参考。",
                 lambda m:_family_lines(m[0].replace("。\nWi-Fi","。Wi-Fi")),value)
    value=re.sub(r"入户门锁：状态无法确认；最近一次事件为([^。\n]+)（历史记录，不代表当前状态）。",
                 r"入户门锁：状态未知\n最近一次记录：\1（不代表当前状态）",value)
    value=re.sub(r"(\d+)个有效监测区域平均温度：(-?\d+(?:\.\d+)?℃)。\1个有效监测区域平均湿度：(\d+(?:\.\d+)?%)。",
                 r"平均温度：\2\n平均湿度：\3\n监测区域：\1个",value)
    value=re.sub(r"平均温度：(-?\d+(?:\.\d+)?℃)（(\d+)个有效监测区域）\n平均湿度：(\d+(?:\.\d+)?%)（\2个有效监测区域）",
                 r"平均温度：\1\n平均湿度：\3\n监测区域：\2个",value)
    # Keep measured presence distinct from actual human occupancy.
    if any(i.startswith("home.presence.") for i in ids):
        value=value.replace("未检测到人体","未检测到人员").replace("检测到人体","检测到人员")
        def duration(m):
            minutes=int(m[1])
            h,n=divmod(minutes,60)
            return "已持续"+(str(h)+"小时"+(str(n)+"分钟" if n else "") if h else str(n)+"分钟")
        value=re.sub(r"设备报告已持续(\d+)分钟",duration,value)
    value=value.replace("未确认到异常，但部分项目无法核实；数据不可用：",
                        "暂未确认到异常，部分项目无法核实\n数据不可用：")
    value=value.replace("未监测窗户、实时烟雾和燃气泄漏；洗衣机关机时不判断故障。",
                        "未监测窗户、实时烟雾和燃气泄漏。\n洗衣机关机时不判断故障。")
    if "home.overview.overview_all" in ids:
        value=value.replace("已监测家电运行：","已确认正在运行：")
        value=value.replace("已确认开启或运行的项目：","已确认开启或运行：")
        value=value.replace("；热水器燃烧状态未统计。","\n热水器燃烧状态未统计。")
    return value

def _appliance_style(value,ids):
    if all(i.startswith("appliance.purifier.") for i in ids):
        value=value.replace("最近上报制水量：","最近制水量（设备上报）：")
        value=value.replace("最近上报制水时间：","制水耗时（设备上报）：")
        value=value.replace("当前未达更换提醒阈值","暂未达到更换阈值")
        value=re.sub(r"(?m)^(PPC|RO)滤芯：剩余(\d+(?:\.\d+)?)%，设备估计剩余(\d+)天$",
                     r"\1滤芯：\2%（预计剩余\3天）",value)
    if all(i.startswith("appliance.ac.") for i in ids):
        value=value.replace("空调关闭时无当前运行参数，设备报告室温可能未实时刷新。",
                            "空调已关闭，无实时运行参数；室温为最近上报值。")
    if all(i.startswith("appliance.bath.") for i in ids):
        # Only collapse a confirmed off + not-running pair, preserving
        # an independent temperature reading and all missing data.
        for label in ("暖风","换气","吹风"):
            value=value.replace(label+"：已关闭。\n"+label+"档位：未运行。",label+"：已关闭。")
    return value

def polish_native_reply(value,capability_ids):
    """Only final, verified Native replies; keep mixed/error routes unchanged."""
    if not isinstance(value,str) or not value:
        return value
    ids=set(capability_ids)
    if not ids or any(not isinstance(i,str) for i in ids):
        return value
    families={i.split(".",1)[0] for i in ids}
    if families=={"utility"}:
        return _utility_style(value,ids)
    if families=={"lights"}:
        return _lights_style(value,ids)
    if families=={"home"}:
        return _home_style(value,ids)
    if families=={"appliance"}:
        return _appliance_style(value,ids)
    return value
