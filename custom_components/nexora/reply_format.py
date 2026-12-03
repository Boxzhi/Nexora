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
            "低于25元，建议尽快充值":"（余额过低，请及时充值）",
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
        if hint is None:
            n=float(amount[:-1])
            hint="低于25元，建议尽快充值" if n<25 else "低于50元，建议适时充值" if n<50 else "余额正常"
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

def _single_account(value,ids,presentation):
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
            return row+"\n更新时间："+m[4].replace("数据不可用","暂不可用") if row else value
    for expected,owner,label,name in configs:
        if ids==expected:
            m=re.fullmatch(re.escape(name)+r" · 账户余额\n\n"+re.escape(label)+r"：("+_ACCOUNT_AMOUNT+r")。\n"+re.escape(owner)+r"：("+_DEBT+r")。",value)
            if m:
                row=_account_line(name,m[1],m[2])
                if row:
                    update=next((presentation.get(i,{}).get("balance_update") for i in expected if i.endswith(".balance")),None)
                    return row+("\n更新时间："+update.replace("数据不可用","暂不可用") if update is not None else "")
                return value
    return value

def _account_period_title(owner,period):
    """Keep electric account identity, omit singleton supplier names."""
    if owner=="抚州公用水务":
        return period+"水费账单"
    if owner=="华润燃气":
        return period+"燃气账单"
    return owner+period+"账单"

def _annual_title(owner,year):
    return (year+"年度水费账单累计" if owner=="抚州公用水务" else
            year+"年度燃气账单累计" if owner=="华润燃气" else owner+year+"年度账单累计")

def _utility_style(value,ids,presentation,now):
    value=_account_overview(value,ids)
    value=_single_account(value,ids,presentation)
    if len(ids)==1 and next(iter(ids)).endswith(".balance"):
        m=re.fullmatch(r"([^：；。\n]+)电费余额：(.*?)。",value)
        g=re.fullmatch(r"华润燃气(?:燃气)?账户余额：(.*?)。",value)
        w=re.fullmatch(r"抚州公用水务账户余额：(.*?)。",value)
        if m or g or w:
            label=m[1]+"电费" if m else "燃气费" if g else "水费"
            amount=m[2] if m else (g or w)[1]
            if re.fullmatch(_ACCOUNT_AMOUNT,amount):
                # A direct balance query must retain its requested amount,
                # not infer independent gas/water debt from its sign.
                hint=""
                if amount!="数据不可用" and float(amount[:-1])>=0:
                    n=float(amount[:-1])
                    hint=("（余额过低，请及时充值）" if n<25 else "（余额不足）" if n<50 else "")
                value=label+"余额："+amount.replace("数据不可用","暂不可用")+hint
                update=presentation.get(next(iter(ids)),{}).get("balance_update")
                if update is not None:
                    value+="\n更新时间："+update.replace("数据不可用","暂不可用")
                return value
    head,sep,body=value.partition("\n\n")
    # Reformat both metrics only after their account and period agree.
    if len(ids)==2 and sep:
        m=re.fullmatch(r"([^：；。\n]{1,70}?)(\d{4}年(?:\d{1,2}月)?)(?:账单累计|账单)?(用电量|用水量|用气量)：(暂无该月正式账单|暂无该月账单数据|暂无有效账单数据)。\n\1\2(?:账单累计|账单)?(电费|水费|燃气费)：\4。",body)
        if m and (m[3],m[5]) in {("用电量","电费"),("用水量","水费"),("用气量","燃气费")}:
            title=_annual_title(m[1],m[2][:-1]) if m[4]=="暂无有效账单数据" else _account_period_title(m[1],m[2])
            return render_section(title,[{"暂无该月账单数据":"暂无该月账单","暂无有效账单数据":"暂无有效账单"}.get(m[4],m[4])])
        m=re.fullmatch(r"([^：；。\n]+) · 最近用电\n\n\1最近一日用电量：([^。\n]+?度)（数据所属日期：(\d{4}-\d{2}-\d{2})）。\n\1(\d{4})年(\d{1,2})月日均用电量：([^。\n]+?度)（截至(\d{4}-\d{2}-\d{2})，(\d+)天有效记录）。",value)
        if m:
            return render_section(m[1]+"最近用电",["最近一日用电："+m[2],"用电日期："+m[3],"",m[5]+"月日均用电："+m[6],"统计截至"+m[7]+"，共"+m[8]+"天记录"])
        m=re.fullmatch(r"([^：；。\n]+) · 本年用电统计\n\n\1年度用电量：([^。\n]+?度)（数据所属年份：(\d{4})）。\n\1年度电费：([^。\n]+?元)（数据所属年份：\3）。",value)
        if m:
            return render_section(m[1]+m[3]+"年用电统计",["累计用电："+m[2],"累计电费："+m[4]])
        m=re.fullmatch(r"([^：；。\n]+) · 月度账单查询 · 本月\n\n\1(\d{4}年\d{1,2}月)用电量：([^。\n]+?度)（截至(\d{4}-\d{2}-\d{2})，(\d+)天有效记录）。\n\1\2电费：暂无该月正式账单。",value)
        if m:
            return render_section(m[1]+m[2]+"账单",["累计用电："+m[3],"统计截至"+m[4]+"，共"+m[5]+"天记录","","电费：账单未出"])
    m=re.fullmatch(r"([^：；。\n]+) · 最新月度账单\n\n账单月份：(\d{4})-(\d{2})\n(用电量：[^\n]+)\n(电费：[^\n]+)",value)
    if m:
        return render_section(m[1]+m[2]+"年"+str(int(m[3]))+"月账单",[m[4],m[5]])
    m=re.fullmatch(r"([^：；。\n]+) · (\d{4}年\d{1,2}月)账单\n\n((?:用电量|用水量|用气量)：[^\n]+)\n((?:电费|水费|燃气费)：[^\n]+)(?:\n\n（月度账单）)?",value)
    if m:
        return render_section(_account_period_title(m[1],m[2]),[m[3],m[4]])
    m=re.fullmatch(r"([^：；。\n]+) · (\d{4})年度账单累计\n\n([^\n]+)\n([^\n]+)(?:\n\n（([^）\n]+)）)?",value)
    if m:
        lines=[m[3],m[4]]
        if m[5]:
            q=re.fullmatch(r"(\d+)期有效账单；本月暂无账单",m[5])
            missing=re.fullmatch(r"(\d+)期有效账单；缺失或异常月份：([^；]+)，仅为已知账单合计",m[5])
            if q:
                month=str(now.month)+"月" if now is not None else "本月"
                lines+=["","已统计"+q[1]+"期账单，"+month+"账单未出"]
            elif missing:
                lines+=["","仅合计"+missing[1]+"期有效账单","缺失或异常："+missing[2]]
            else:
                lines+=["","（"+m[5]+"）"]
        return render_section(_annual_title(m[1],m[2]),lines)
    m=re.fullmatch(r"(抚州公用水务|华润燃气) · 本期账单\n\n账单月份：(\d{4})-(\d{2})\n(.+)",value,re.S)
    if m:
        body=m[4]
        body=re.sub(r"(?m)^本期(用水量|用气量|水费|表读数)：",r"\1：",body)
        body=body.replace("本期燃气账单：","燃气费：").replace("最近抄表日期：","抄表日期：")
        body=re.sub(r"(?m)^(燃气费：[^\n]+)\n本期结算状态：全部结清$",r"\1（已结清）",body)
        return render_section(_account_period_title(m[1],m[2]+"年"+str(int(m[3]))+"月"),[body])
    if value.startswith("华润燃气 · 最近缴费记录\n\n"):
        value=value.replace("华润燃气 · 最近缴费记录","最近燃气缴费",1)
        value=re.sub(r"(?m)^缴费(金额|时间|渠道)：",r"\1：",value)
    elif value.startswith("华润燃气 · 年度缴费统计\n\n"):
        years={p.get("stat_year") for p in presentation.values() if p.get("stat_year") is not None}
        title=(str(next(iter(years)))+"年度燃气缴费") if len(years)==1 else "年度燃气缴费"
        value=value.replace("华润燃气 · 年度缴费统计",title,1)
    value=value.replace("数据更新时间：","更新时间：")
    m=re.fullmatch(r"华润燃气按最近阶梯数据处于第([123])阶梯；第一阶梯剩余(\d+(?:\.\d+)?)立方米，第二阶梯剩余(\d+(?:\.\d+)?)立方米。",value)
    if m:
        return render_section("当前用气阶梯",["当前阶梯："+("第一","第二","第三")[int(m[1])-1]+"阶梯","第一阶梯剩余："+m[2]+"立方米","第二阶梯剩余："+m[3]+"立方米"])
    if value.startswith("华润燃气 · 阶梯详情\n\n"):
        value=value.replace("华润燃气 · 阶梯详情","燃气阶梯详情（最近数据）",1)
        value=re.sub(r"按最近阶梯数据处于第([123])阶梯。",lambda m:"当前阶梯："+("第一","第二","第三")[int(m[1])-1]+"阶梯",value)
        value=re.sub(r"(?m)^周期累计已用：(\d+(?:\.\d+)?)立方米\n剩余气量：(\d+(?:\.\d+)?)立方米\n总额度：(\d+(?:\.\d+)?)立方米$",r"周期已用：\1 / \3立方米\n剩余：\2立方米",value)
        value=value.replace("气价：数据不可用","气价：暂不可用")
    value=re.sub(r"(?m)^(.*?用电量：)数据尚未获取（最新记录：(\d{4}-\d{2}-\d{2})）。$",r"\1暂无数据\n最新记录：\2",value)
    value=re.sub(r"(?m)^(.*?用电量：)超出每日历史覆盖范围（最早记录：(\d{4}-\d{2}-\d{2})）。$",r"\1超出历史记录范围\n最早记录：\2",value)
    value=re.sub(r"(?m)^([^。\n]+)年度(用电量|电费)：([^。\n]+)（数据所属年份：(\d{4})）。$",lambda m:m[1]+m[4]+"年累计"+("用电" if m[2]=="用电量" else "电费")+"："+m[3],value)
    if len(ids)==1:
        value=re.sub(r"(?m)^([^：；。\n]+\d{4}年\d{1,2}月(?:用电量|电费|用气量|燃气费)：-?\d+(?:\.\d+)?(?:度|元|立方米))（月度账单）。$",r"\1",value)
        value=re.sub(r"^华润燃气(?=\d{4}年\d{1,2}月(?:燃气费|用气量)：)","",value)
        value=re.sub(r"^抚州公用水务(\d{4}年\d{1,2}月)账单(水费|用水量)：",r"\1\2：",value)
    value=re.sub(r"(?m)^([^：；。\n]+电费)余额记录更新时间：",r"\1余额更新时间：",value)
    value=value.replace("燃气数据抓取时间：","燃气更新时间：").replace("华润燃气更新时间：","燃气更新时间：")
    value=value.replace("水务余额抓取时间：","水费余额更新时间：").replace("抚州公用水务余额抓取时间：","水费余额更新时间：").replace("账单抓取时间：","水费账单更新时间：")
    value=re.sub(r"范围内缺少0(月|个?月|天)(?=[；。])","该区间记录完整",value)
    if len(ids)==1 and any(i.startswith("utility.summary.") and ".updates" in i for i in ids):
        title="全部账户数据更新时间" if any(i.endswith("updates_all") for i in ids) else "主住所数据更新时间"
        value=render_section(title,[value])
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

def polish_native_reply(value,capability_ids,*,presentation=None,now=None):
    """Only final, verified Native replies; keep mixed/error routes unchanged."""
    if not isinstance(value,str) or not value:
        return value
    ids=set(capability_ids)
    if not ids or any(not isinstance(i,str) for i in ids):
        return value
    families={i.split(".",1)[0] for i in ids}
    if families=={"utility"}:
        return _utility_style(value,ids,presentation or {},now)
    if families=={"lights"}:
        return _lights_style(value,ids)
    if families=={"home"}:
        return _home_style(value,ids)
    if families=={"appliance"}:
        return _appliance_style(value,ids)
    return value


def polish_local_reply(value):
    # Exact local messages only. Never rewrite AI replies, errors, menus,
    # parameter protocols, or attempt to classify an unmatched query here.
    return {
        "查询上下文已失效，请补充查询对象，或发送 help。":"请重新说明要查询的内容，或发送 help 查看菜单。",
        "请补充查询对象或账期，当前没有足够的本地查询上下文。":"请说明要查询的对象或账期。",
        "查询日期无效，请检查年月日。":"日期无效，请重新输入。",
        "查询日期无效：不能查询未来日期。":"暂不支持查询未来日期。",
        "查询存在歧义，请明确查询对象及指标。":"请明确要查询的对象及指标。",
        "这条家庭实时查询尚未匹配已注册的查询能力，无法确认实际数据。请明确设备、账户和查询项目，或发送 help。":"暂不支持该查询。\n发送 help 查看支持的查询项目。",
        "Nexora 仅支持只读查询，不执行设备控制。":"Nexora 目前仅支持查询，暂不支持设备控制。",
    }.get(value,value)
