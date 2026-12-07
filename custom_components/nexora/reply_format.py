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
            return render_section(m[1]+"最近用电",["最近一日用电："+m[2],"用电日期："+m[3],"",m[5]+"月日均用电："+m[6],"统计截至"+(str(int(m[7][5:7]))+"月"+str(int(m[7][8:]))+"日" if m[7][:4]==m[4] else m[7])+"，共"+m[8]+"天记录"])
        m=re.fullmatch(r"([^：；。\n]+) · 本年用电统计\n\n\1年度用电量：([^。\n]+?度)（数据所属年份：(\d{4})）。\n\1年度电费：([^。\n]+?元)（数据所属年份：\3）。",value)
        if m:
            return render_section(m[1]+m[3]+"年用电统计",["累计用电："+m[2],"累计电费："+m[4]])
        m=re.fullmatch(r"([^：；。\n]+) · 月度账单查询 · 本月\n\n\1(\d{4}年\d{1,2}月)用电量：([^。\n]+?度)（截至(\d{4}-\d{2}-\d{2})，(\d+)天有效记录）。\n\1\2电费：暂无该月正式账单。",value)
        if m:
            return render_section(m[1]+m[2]+"账单",["累计用电："+m[3],"统计截至"+str(int(m[4][5:7]))+"月"+str(int(m[4][8:]))+"日，共"+m[5]+"天记录","","电费：账单未出"])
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
                lines+=["","仅合计"+missing[1]+"期有效账单","缺失或异常："+"、".join(x.removesuffix("月")+"月" for x in missing[2].split("、"))]
            else:
                lines+=["","（"+m[5]+"）"]
        return render_section(_annual_title(m[1],m[2]),lines)
    m=re.fullmatch(r"(抚州公用水务|华润燃气) · 本期账单\n\n账单月份：(\d{4})-(\d{2})\n(.+)",value,re.S)
    if m:
        body=m[4]
        body=re.sub(r"(?m)^本期(用水量|用气量|水费|表读数)：",r"\1：",body)
        body=body.replace("\n\n上期用气量：","\n上期用气量：").replace("本期燃气账单：","燃气费：").replace("最近抄表日期：","抄表日期：").replace("本年累计用气量：","本年累计用气：")
        body=re.sub(r"（抄表日期：(\d{4}-\d{2}-\d{2})）",r"（\1抄表）",body)
        body=re.sub(r"(?m)^(燃气费：[^\n]+)\n本期结算状态：全部结清$",r"\1（已结清）",body)
        return render_section(_account_period_title(m[1],m[2]+"年"+str(int(m[3]))+"月"),[body])
    if value.startswith("华润燃气 · 最近缴费记录\n\n"):
        value=value.replace("华润燃气 · 最近缴费记录","最近燃气缴费",1)
        value=re.sub(r"(?m)^缴费(金额|时间|渠道)：",r"\1：",value)
    elif value.startswith("华润燃气 · 年度缴费统计\n\n"):
        years={p.get("stat_year") for p in presentation.values() if p.get("stat_year") is not None}
        title=(str(next(iter(years)))+"年度燃气缴费") if len(years)==1 else "年度燃气缴费"
        value=value.replace("华润燃气 · 年度缴费统计",title,1).replace("\n数据更新时间：","\n\n数据更新时间：")
    value=value.replace("数据更新时间：","更新时间：")
    m=re.fullmatch(r"华润燃气按最近阶梯数据处于第([123])阶梯；第一阶梯剩余(\d+(?:\.\d+)?)立方米，第二阶梯剩余(\d+(?:\.\d+)?)立方米。",value)
    if m:
        return render_section("当前用气阶梯",["当前阶梯："+("第一","第二","第三")[int(m[1])-1]+"阶梯","第一阶梯剩余："+m[2]+"立方米","第二阶梯剩余："+m[3]+"立方米"])
    if value.startswith("华润燃气 · 阶梯详情\n\n"):
        value=value.replace("华润燃气 · 阶梯详情\n\n","燃气阶梯详情（最近数据）\n\n",1)
        value=re.sub(r"按最近阶梯数据处于第([123])阶梯。",lambda m:"当前阶梯："+("第一","第二","第三")[int(m[1])-1]+"阶梯",value)
        value=re.sub(r"(?m)^周期累计已用：(\d+(?:\.\d+)?)立方米\n剩余气量：(\d+(?:\.\d+)?)立方米\n总额度：(\d+(?:\.\d+)?)立方米$",r"周期已用：\1 / \3立方米\n剩余：\2立方米",value)
        value=value.replace("气价：数据不可用","气价：暂不可用").replace("周期累计已用：","周期已用：")
        footer="\n\n覆盖限制适用于：燃气第二阶梯气价；燃气第三阶梯气价。\n"+COVERAGE_NOTE
        if value.endswith(footer) and value.count("气价：暂不可用")==2:
            value=value.removesuffix(footer)
    value=re.sub(r"(?m)^(.*?用电量：)数据尚未获取（最新记录：(\d{4}-\d{2}-\d{2})）。$",r"\1暂无数据\n最新记录：\2",value)
    value=re.sub(r"(?m)^(.*?用电量：)超出每日历史覆盖范围（最早记录：(\d{4}-\d{2}-\d{2})）。$",r"\1超出历史记录范围\n最早记录：\2",value)
    value=re.sub(r"(?m)^([^。\n]+)年度(用电量|电费)：([^。\n]+)（数据所属年份：(\d{4})）。$",lambda m:m[1]+m[4]+"年累计"+("用电" if m[2]=="用电量" else "电费")+"："+m[3],value)
    if len(ids)==1:
        value=re.sub(r"(?m)^([^：；。\n]+\d{4}年\d{1,2}月(?:用电量|电费|用气量|燃气费)：-?\d+(?:\.\d+)?(?:度|元|立方米))（月度账单）。$",r"\1",value)
        value=re.sub(r"^华润燃气(?=\d{4}年\d{1,2}月(?:燃气费|用气量)：)","",value)
        value=re.sub(r"^抚州公用水务(\d{4}年\d{1,2}月)账单(水费|用水量)：",r"\1\2：",value)
        value=re.sub(r"(?m)^([^。\n]+(?:用电量|水费|燃气费)：-?\d+(?:\.\d+)?(?:度|元))。$",r"\1",value)
    value=re.sub(r"(?m)^([^：；。\n]+电费)余额记录更新时间：",r"\1余额更新时间：",value)
    value=value.replace("燃气数据抓取时间：","燃气更新时间：").replace("华润燃气更新时间：","燃气更新时间：")
    value=value.replace("抚州公用水务余额抓取时间：","水费余额更新时间：").replace("水务余额抓取时间：","水费余额更新时间：").replace("账单抓取时间：","水费账单更新时间：")
    value=re.sub(r"范围内缺少0(月|个?月|天)(?=[；。])","该区间记录完整",value)
    if any(i.endswith(".h_coverage") for i in ids):
        heading,sep,body=value.partition("\n\n")
        if sep and heading.endswith(" · 数据详情"):
            label=heading.removesuffix(" · 数据详情")
            title=label+"电费数据详情" if label not in ("水费","燃气费") else ("水费数据详情" if label=="水费" else "燃气数据详情")
            owner=("抚州公用水务" if label=="水费" else "华润燃气" if label=="燃气费" else label)
            rows=body.splitlines()
            coverage=next((x for x in rows if x.startswith(owner+"历史账单：")),None)
            if coverage:
                parts=coverage.removeprefix(owner).removesuffix("。").split("；")
                results=[];gaps=[]
                for part in parts:
                    m=re.fullmatch(r"(历史账单|每日用电)：([^，；\n]+)，共(\d+)(个月|天)，(?:该区间记录完整|范围内缺少(\d+)(个月|天))",part)
                    if not m:
                        break
                    results.append(m[1]+"："+m[2]+"（"+m[3]+m[4]+"）")
                    if m[5] and int(m[5])>0:
                        gaps.append(m[1]+"范围内缺少"+m[5]+m[6])
                else:
                    updates="\n".join(x for x in rows if x!=coverage)
                    updates=updates.replace(label+"电费余额更新时间：","余额更新时间：").replace("水费余额更新时间：","余额更新时间：").replace("水费账单更新时间：","账单更新时间：").replace("燃气更新时间：","更新时间：")
                    updates=updates.replace("；","\n").replace("。","")
                    if len(results)==1 and gaps:
                        gaps=[gaps[0].replace("历史账单范围内","上述范围内",1)]
                    return render_section(title,[updates,"",*results,*gaps] if gaps else [updates,"",*results,"上述范围内记录完整"])
    if len(ids)==1 and any(i.startswith("utility.summary.") and ".updates" in i for i in ids):
        title="全部账户数据更新时间" if any(i.endswith("updates_all") for i in ids) else "主住所数据更新时间"
        value=render_section(title,[value.removesuffix("。")])
    return value

def _gas_unavailable_style(value,ids):
    """Only exact, complete known replies with uniform unavailable evidence."""
    basic="utility.gas.basic."
    pay="utility.gas.pay."
    tier="utility.gas.tier."
    note="\n\n"+COVERAGE_NOTE
    if ids=={basic+"balance",basic+"debt"}:
        raw="燃气费 · 账户余额\n\n华润燃气账户余额：数据不可用。\n华润燃气：欠费情况暂无法确认。"
        if value in (raw,raw+note):
            return render_section("华润燃气 · 账户余额",["余额及欠费情况暂无法确认"])
    if ids=={basic+x for x in ("latest_usage","latest_cost","prior_usage","read","meter","settlement","year_usage")}:
        raw=("燃气费 · 本期账单\n\n"
             "华润燃气本期用气量：数据不可用（账单月份：数据不可用）。\n"
             "华润燃气本期燃气账单：数据不可用（账单月份：数据不可用）。\n"
             "华润燃气上期用气量：数据不可用（抄表日期：数据不可用）。\n"
             "华润燃气最近抄表日期：数据不可用。\n"
             "华润燃气本期表读数：数据不可用（账单月份：数据不可用）。\n"
             "华润燃气本期结算状态：数据不可用（账单月份：数据不可用）。\n"
             "华润燃气本年累计用气量：数据不可用。")
        footer="\n\n覆盖限制适用于：本期用气量；本期燃气账单；上期用气量；燃气本期表读数；今年累计用气量。\n"+COVERAGE_NOTE
        if value in (raw,raw+footer):
            return render_section("华润燃气 · 本期账单",["账单及本年用气数据暂不可用"])
    stale="数据非最新，暂无法确认"
    if ids=={tier+x for x in ("tier","tier1_price","tier1_used","tier1_remaining","tier1_limit","tier2_price","tier2_used","tier2_remaining","tier2_limit","tier3_price","tier3_used")}:
        groups=["\n".join([name,*[label+"："+stale for label in labels]])
                for name,labels in (("第一阶梯",("气价","周期已用","剩余气量","总额度")),
                                    ("第二阶梯",("气价","周期已用","剩余气量","总额度")),
                                    ("第三阶梯",("气价","周期已用")))]
        raw="燃气阶梯详情（最近数据）\n\n华润燃气当前阶梯暂无法确认。\n\n"+"\n\n".join(groups)
        if value in (raw,raw+note):
            return render_section("燃气阶梯详情",["阶梯数据非最新，暂无法确认"])
    if ids=={pay+x for x in ("last_pay","last_pay_date","last_pay_channel","payment_update")}:
        m=re.fullmatch(r"最近燃气缴费\n\n金额："+stale+r"\n时间："+stale+r"\n渠道："+stale+r"\n更新时间：(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})（非最新状态）",value)
        if m:
            return render_section("最近燃气缴费",[stale,"","更新时间："+m[1]])
    if ids=={pay+x for x in ("year_pay","year_pay_count","payment_update")}:
        m=re.fullmatch(r"((?:\d{4})?年度燃气缴费)\n\n累计缴费："+stale+r"\n缴费次数："+stale+r"\n\n更新时间：(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})（非最新状态）",value)
        if m:
            return render_section(m[1],[stale,"","更新时间："+m[2]])
    return value


def _gas_entered_tiers(value,ids):
    """Project the verified full tier reply, never infer a missing reading."""
    from decimal import Decimal
    tier="utility.gas.tier."
    if ids!={tier+x for x in ("tier","tier1_price","tier1_used","tier1_remaining","tier1_limit","tier2_price","tier2_used","tier2_remaining","tier2_limit","tier3_price","tier3_used")}:
        return value
    sections=value.split("\n\n")
    if len(sections) not in (5,6) or sections[0]!="燃气阶梯详情（最近数据）":
        return value
    names=("第一阶梯","第二阶梯","第三阶梯")
    current=re.fullmatch(r"当前阶梯：(第一阶梯|第二阶梯|第三阶梯)",sections[1])
    if not current:
        return value
    level=names.index(current[1])
    num=r"\d+(?:\.\d+)?"
    groups=[]
    missing_prices=[]
    for i,name in enumerate(names):
        lines=sections[i+2].split("\n")
        if not lines or lines[0]!=name:
            return value
        if len(lines)!=(4 if i<2 else 3):
            return value
        price=re.fullmatch(r"气价：("+num+r")元/立方米",lines[1])
        if not price and lines[1]!="气价：暂不可用":
            return value
        if not price:
            missing_prices.append("燃气"+name+"气价")
        if i<2:
            used=re.fullmatch(r"周期已用：("+num+r") / ("+num+r")立方米",lines[2])
            remaining=re.fullmatch(r"剩余：("+num+r")立方米",lines[3])
            if not used or not remaining:
                return value
            u,limit,rest=map(Decimal,(used[1],used[2],remaining[1]))
            # The provider rounds display quantities to 0.001; never
            # repair discrepancies or assume unknown later consumption is zero.
            if limit<=0 or abs(u+rest-limit)>Decimal("0.0015"):
                return value
            if i<level and (rest!=0 or u!=limit):
                return value
            if i==level and rest<=0:
                return value
            if i>level and (u!=0 or rest!=limit):
                return value
            usage="已用："+used[1]+" / "+used[2]+" m³"
        else:
            used=re.fullmatch(r"周期已用：("+num+r")立方米",lines[2])
            if not used or (i>level and Decimal(used[1])!=0):
                return value
            usage="已用："+used[1]+" m³"
        out=[name+("（当前）" if i==level else "")]
        if price:
            out.append("气价："+price[1]+"元/m³")
        out.append(usage)
        if i==level and i<2:
            out.append("剩余："+remaining[1]+" m³")
        groups.append("\n".join(out))
    if len(sections)==6:
        # Only suppress the exact coverage footer for omitted unavailable
        # prices; any other warning remains untouched.
        expected="覆盖限制适用于："+"；".join(missing_prices)+"。\n"+COVERAGE_NOTE
        if not missing_prices or sections[5]!=expected:
            return value
    return "燃气阶梯详情\n\n"+"\n\n".join(groups[:level+1])


def _lights_style(value,ids):
    head,sep,body=value.partition("\n\n")
    title=head.replace("灯光 · 全屋照明概况","全屋照明概况").replace("灯光 · 灯光异常","全屋灯光异常")
    if sep and re.fullmatch(r"[^：；。\n]+ · (?:照明状态|灯光异常)",title):
        title=title.replace(" · ","")
    # Only compress complete lists in a confirmed normal overview. Names,
    # counts and both lists must agree. No assumption about absent devices.
    if (sep and all(any(i.endswith("."+m) for i in ids)
                     for m in ("total","list_on","list_off","offline"))
            and body.endswith("\n离线检查：暂未检测到不可用灯具。")):
        data=body.removesuffix("\n离线检查：暂未检测到不可用灯具。").rstrip("\n")
        total=re.match(r"灯具总数：(\d+)组\n",data)
        if total:
            parts=data[total.end():]
            pattern=(r"已开启：(\d+)组(?:（([^（）\n]+)）|\n\n已开启灯具：\n([^。]+?))?\n+"
                     r"已关闭：(\d+)组(?:（([^（）\n]+)）|\n\n已关闭灯具：\n([^。]+?))?")
            m=re.fullmatch(pattern,parts)
            if m:
                a,b=int(m[1]),int(m[4])
                def names(n,x,y):
                    raw=x or y
                    return re.split(r"[、\n]",raw) if raw else []
                on,off=names(a,m[2],m[3]),names(b,m[5],m[6])
                n=int(total[1])
                if n>0 and a+b==n and len(on)==a and len(off)==b and len(set(on+off))==n and all(on+off):
                    if n==1:
                        return render_section(title,[(on or off)[0]+"："+("已开启" if a else "已关闭")])
                    if b==n:
                        return render_section(title,[str(n)+"组灯具均已关闭"])
                    return render_section(title,["灯具总数："+str(n)+"组","已开启"+str(a)+"组："+"、".join(on)])
    if sep and all(any(i.endswith("."+m) for i in ids) for m in ("total","list_on","list_off","offline")):
        lines=body.splitlines()
        # Raw abnormal list replies repeat the same unknown/unavailable
        # memberships. Cross-check the repetitions before combining.
        n=None;groups={};recognized=True
        def record(kind,count,raw):
            names=raw.split("、") if raw else []
            row=(int(count),names)
            if len(names)!=row[0] or len(set(names))!=len(names) or (kind in groups and groups[kind]!=row):
                return False
            groups[kind]=row
            return True
        footer=[]
        for line in lines:
            if line in ("",COVERAGE_NOTE):
                if line: footer.append(line)
                continue
            m=re.fullmatch(r"灯具总数：(\d+)组",line)
            if m:
                if n is not None: recognized=False;break
                n=int(m[1]);continue
            m=re.fullmatch(r"已(开启|关闭)：(\d+)组(?:（([^（）\n]+)）)?",line)
            if m:
                recognized=record(m[1],m[2],m[3])
                if not recognized:break
                continue
            for clause in filter(None,line.split("。")):
                m=re.fullmatch(r"(?:[^：；。\n]*?当前有|[^：；。\n]*?有|另有|离线检查：)(\d+)组灯具(开启|关闭|不可用|状态未知)：([^：；。\n]+)",clause)
                if m:
                    recognized=record(m[2],m[1],m[3])
                else:
                    m=re.fullmatch(r"[^：；。\n]*?暂未检测到(开启|关闭)的灯具",clause)
                    if m: recognized=record(m[1],0,None)
                    elif re.fullmatch(r"(?:离线检查：)?[^：；。\n]*?暂未检测到不可用灯具",clause):
                        recognized=record("不可用",0,None)
                    else: recognized=False
                if not recognized:break
            if not recognized:break
        if recognized and n and {"开启","关闭"}<=set(groups) and ("不可用" in groups or "状态未知" in groups):
            all_names=[x for _,names in groups.values() for x in names]
            if len(all_names)==n==len(set(all_names)) and any(groups.get(k,(0,[]))[0] for k in ("不可用","状态未知")):
                rows=["灯具总数："+str(n)+"组"]
                count,names=groups["开启"]
                rows.append("已开启"+str(count)+"组"+("："+"、".join(names) if count else ""))
                rows.append("")
                for k in ("不可用","状态未知"):
                    count,names=groups.get(k,(0,[]))
                    if count: rows.append(k+str(count)+"组："+"、".join(names))
                return render_section(title,rows+footer)
    if sep and any(i.startswith("lights.fixtures.") and i.endswith(".single_state") for i in ids):
        m=re.fullmatch(r"状态：已关闭。(?:\n实时(?:亮度、色温|亮度|色温)：灯具已关闭，无法获取。)?",body)
        if m:
            return title+"：已关闭"
        if body=="状态：已开启。":
            return title+"：已开启"
    # Preserve confirmed on-state, parameter support, and unknown readings.
    # A fixture scene may report actual parameters with a repeated device name.
    if sep and any(i.startswith("lights.fixtures.") and i.endswith(".single_state") for i in ids):
        rows=body.splitlines()
        if rows and rows[0]=="状态：已开启。":
            result=["状态：已开启"];seen=set()
            for line in rows[1:]:
                m=re.fullmatch(re.escape(head)+r"当前(亮度|色温)为(\d+(?:\.\d+)?(?:%| K))。",line)
                if m and m[1] not in seen and ((m[1]=="亮度" and m[2].endswith("%")) or (m[1]=="色温" and m[2].endswith(" K"))):
                    seen.add(m[1]);result.append(m[1]+"："+m[2])
                    continue
                m=re.fullmatch(r"(亮度|色温)调节：不支持。",line)
                if m and m[1] not in seen:
                    seen.add(m[1]);continue
                m=re.fullmatch(r"(亮度|色温)：(数据不可用|暂不可用)。",line)
                if m and m[1] not in seen:
                    seen.add(m[1]);result.append(m[1]+"：暂不可用");continue
                m=re.fullmatch(re.escape(head)+r"当前(亮度|色温)数据不可用。",line)
                if m and m[1] not in seen:
                    seen.add(m[1]);result.append(m[1]+"：暂不可用");continue
                m=re.fullmatch(re.escape(head)+r"的(亮度|色温)调节能力暂时无法确认。",line)
                if m and m[1] not in seen:
                    seen.add(m[1]);result.append(m[1]+"调节能力：未知");continue
                if line==head+"当前未处于色温模式，无法获取实时色温。" and "色温" not in seen:
                    seen.add("色温");result.append("色温：当前非色温模式");continue
                # Unknown shapes and coverage/error notices stay untouched.
                break
            else:
                if seen:
                    return render_section(head,result) if len(result)>1 else title+"：已开启"
    if body=="灯光异常：暂未检测到不可用灯具，所有灯具状态正常。":
        return render_section(title,["未发现异常灯具"])
    # Unknown/partial lists keep their source text; never hide unknowns
    # merely because an offline query reported zero unavailable fixtures.
    if sep and title!=head:
        value=title+sep+body
    value=re.sub(r"(?m)^([^：；。\n]+)当前(已开启|已关闭)。$",r"\1：\2",value)
    value=value.replace("当前不可用，暂时无法确认。","：不可用").replace("当前状态未知，暂时无法确认。","：状态未知")
    value=re.sub(r"(?m)^([^。\n]+)当前已关闭，无法获取实时(亮度|色温)。$",r"\1已关闭，无法获取实时\2",value)
    if len(ids)==1 and any(i.endswith((".brightness",".temperature")) for i in ids):
        m=re.fullmatch(r"([^：。\n]+)当前(亮度|色温)为(\d+(?:\.\d+)?(?:%| K))。",value)
        if m: return m[1]+m[2]+"："+m[3]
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
    result=[]
    all_names=[]
    for label,m in (("已连接",a),("未连接",b)):
        n=int(m[1])
        names=m[2].split("、") if m[2] else []
        if len(names)!=n or not all(names):
            return value
        if names:
            result.append(label+"（"+str(n)+"人）："+"、".join(names))
            all_names+=names
    for p in parts[2:]:
        m=re.fullmatch(r"(状态无法确认|未配置)：([^；。]+)",p)
        if not m:
            return value
        names=m[2].split("、")
        if not all(names):
            return value
        all_names+=names
        result.append(m[1].replace("状态无法确认","状态未知")+"（"+str(len(names))+"人）："+m[2])
    if not result or len(set(all_names))!=len(all_names):
        return value
    return "\n".join((*result,"以上为家庭 Wi-Fi 连接状态"))

def _duration(minutes):
    h,n=divmod(int(minutes),60)
    return str(h)+"小时"+(str(n)+"分钟" if n else "") if h else str(n)+"分钟"

def _presence_style(value,ids):
    head,sep,body=value.partition("\n\n")
    if head=="人体感应及光照 · 全屋感应概况" and sep:
        value="全屋感应概况"+sep+body
        # The complete merged presence/lux contract is emitted only when
        # the provider confirms both lists. Missing states are never hidden.
        lines=body.splitlines()
        pattern=r"([^：；。\n]+)：(未检测到人体|已检测到人体|检测到人体) · (\d+(?:\.\d+)? lx)"
        rooms=[re.fullmatch(pattern,l) for l in lines if l and not l.startswith(("最高光照","最低光照"))]
        if rooms and all(rooms) and len({m[1] for m in rooms})==len(rooms):
            value=re.sub("(?m)^"+pattern+"$",lambda m:m[1]+"："+m[3]+(" · 有人" if m[2]!="未检测到人体" else ""),value)
            if COVERAGE_NOTE not in value:
                value=value.replace("光照（有效区域）：","光照：")
            return value
        states={}
        lux={}
        remainder=[]
        for line in lines:
            a=re.fullmatch(r"([^：；。\n]+)：(未检测到人体|已检测到人体|检测到人体|状态无法确认)。?",line)
            b=re.fullmatch(r"([^：；。\n]+)：(\d+(?:\.\d+)? lx|数据不可用)。?",line)
            if a and a[1] not in states:
                states[a[1]]=a[2]
            elif b and b[1] not in lux:
                lux[b[1]]=b[2]
            else:
                remainder.append(line)
        if states and states.keys()==lux.keys() and not any(
                re.match(r"[^：；。\n]+：(未检测到人体|已检测到人体|检测到人体|状态无法确认|\d+(?:\.\d+)? lx|数据不可用)。?$",line)
                for line in remainder):
            output=[]
            for room,state in states.items():
                light=lux[room].replace("数据不可用","光照暂不可用")
                suffix=" · 状态未知" if state=="状态无法确认" else "" if state=="未检测到人体" else " · 有人"
                output.append(room+"："+light+suffix)
            return render_section("全屋感应概况",output+[""]+[line for line in remainder if line])
    if head.startswith("人体感应及光照 · ") and sep and head!="人体感应及光照 · 全屋感应概况":
        room=head.split(" · ",1)[1]
        # Match one named room only; keep a footer if source assessment
        # explicitly reports a limitation. Never merge contradictory readings.
        p=re.escape(room)
        raw=body.splitlines()
        states=[];durations=[];lux=[];other=[]
        for line in raw:
            m=re.fullmatch(p+r"：(未检测到人体|已检测到人体|检测到人体|状态无法确认)(?:，设备报告已持续(\d+)分钟|，持续时间数据不可用)?。",line)
            l=re.fullmatch(p+r"光照度：(\d+(?:\.\d+)? lx|数据不可用)。",line)
            if m:
                states.append("状态未知" if m[1]=="状态无法确认" else "无人" if m[1]=="未检测到人体" else "有人")
                if m[2] is not None:
                    durations.append("已持续："+_duration(m[2]))
                elif "持续时间数据不可用" in line:
                    durations.append("持续时间：暂不可用")
            elif l:
                lux.append("光照度："+l[1].replace("数据不可用","暂不可用"))
            else:
                other.append(line)
        if states and len(set(states))==1 and len(lux)==1 and len(set(durations))<=1 and all(x in ("",COVERAGE_NOTE) for x in other):
            notes=[x for x in other if x]
            if durations==["持续时间：暂不可用"] or set(durations)=={"持续时间：暂不可用"}:
                notes=[]  # The exact missing duration is already shown.
            elif notes:
                notes=["仅反映可用的已绑定数据"]
            return render_section(room+"感应及光照",lux+["人体感应："+states[0]]+list(dict.fromkeys(durations))+notes)
        value=room+"感应及光照"+sep+body
    value=value.replace("未检测到人体","无人").replace("已检测到人体","有人").replace("检测到人体","有人")
    value=re.sub(r"设备报告已持续(\d+)分钟",lambda m:"已持续"+_duration(m[1]),value)
    return value

def _curtain_style(value,ids,presentation):
    from .providers.home.access import curtain_status
    prefix="home.access.curtains."
    if not ids or not all(i.startswith(prefix) for i in ids):
        return None
    aggregate=prefix+"curtains_all" in ids
    grouped=value.startswith("门锁及窗帘 · 全屋窗帘\n\n") or len(ids)>1
    explicit=not aggregate and not grouped and next(iter(ids)).startswith(prefix+"curtain_pos_")
    rows=[]
    # Preserve actual coverage limits already emitted by the executor.
    suffix="\n"+COVERAGE_NOTE if COVERAGE_NOTE in value.splitlines() else ""
    data=[presentation.get(i,{}).get("curtain_rows") for i in sorted(ids)]
    if all(isinstance(group,tuple) and group for group in data):
        for group in data:
            for pair in group:
                rows.append(pair[1 if explicit else 0])
        # Preserve source order for a whole-house aggregate, and menu order
        # for legacy grouped positions rather than lexicographic ID order.
        if grouped and not aggregate:
            order={prefix+"curtain_pos_master":0,prefix+"curtain_pos_secondary":1,prefix+"curtain_pos_living_dining":2}
            rows=[pair[0] for i in sorted(ids,key=lambda x:(order.get(x,99),x))
                  for pair in presentation[i]["curtain_rows"]]
    else:
        # Historical/synthetic speech contract, kept conservative.
        raw=value.partition("\n\n")[2] if grouped else value
        if suffix:
            raw=raw.removesuffix(suffix)
        pieces=raw.strip().split("。")
        if pieces[-1]=="":
            pieces.pop()
        states={"打开":"open","关闭":"closed","正在打开":"opening","正在关闭":"closing","状态无法确认":"unknown"}
        for piece in pieces:
            m=re.fullmatch(r"([^：；。\n]{1,256})：(打开|关闭|正在打开|正在关闭|状态无法确认)(?:，设备报告开合位置(?:(\d+(?:\.\d+)?)%|数据不可用))?",piece.strip())
            if not m:
                return None
            rows.append(m[1]+"："+curtain_status(states[m[2]],m[3],explicit_position=explicit))
    if not rows:
        return None
    return (render_section("全屋窗帘状态",rows) if aggregate or grouped else "\n".join(rows))+suffix

def _home_style(value,ids,presentation=None):
    curtain=_curtain_style(value,ids,presentation or {})
    if curtain is not None:
        return curtain
    # RC.3 overview is already composed from verified role readings.
    if "home.overview.overview_all" in ids and value.startswith("全屋概况\n\n👨‍👩‍👧‍👦 家庭成员（Wi-Fi）\n"):
        return value
    if ("home.family.family_all" in ids and value.startswith("家庭成员（Wi-Fi）\n\n")) or (
            "home.family.family_count_all" in ids and value.startswith("家庭 Wi-Fi 连接人数\n\n")):
        return value
    if any(i.startswith("home.presence.") for i in ids):
        return _presence_style(value,ids)
    if "home.family.family_all" in ids or "home.overview.overview_all" in ids:
        value=re.sub(r"家庭Wi-Fi：[^\n。]+(?:\n[^\n。]+)*。(?:\n)?Wi-Fi仅供在家判断参考。",
                     lambda m:_family_lines(m[0].replace("。\nWi-Fi","。Wi-Fi")),value)
        if "home.family.family_all" in ids and not value.startswith("家庭Wi-Fi："):
            if "状态未知（" in value or "未配置（" in value:
                value=value.removesuffix("\n"+COVERAGE_NOTE)
            value=render_section("家庭成员",[value.replace("\n以上为家庭 Wi-Fi 连接状态","\n\n以上为家庭 Wi-Fi 连接状态")])
    if "home.env.env_all" in ids and value.startswith("环境温湿度 · 全屋环境\n\n"):
        value=value.replace("环境温湿度 · 全屋环境","全屋环境温湿度",1)
        rooms=re.findall(r"(?m)^[^：\n]+：-?\d+(?:\.\d+)?℃ / \d+(?:\.\d+)?%$",value)
        a=re.search(r"平均温度：(-?\d+(?:\.\d+)?℃)（(\d+)个有效监测区域）",value)
        b=re.search(r"平均湿度：(\d+(?:\.\d+)?%)（(\d+)个有效监测区域）",value)
        if a and b and len(rooms)==int(a[2])==int(b[2]) and COVERAGE_NOTE not in value and "数据不可用" not in value:
            value=value.replace(a[0],"平均温度："+a[1]).replace(b[0],"平均湿度："+b[1]).replace("（有效区域）：","：")
    m=re.fullmatch(r"([^：；。\n]+)温度：(-?\d+(?:\.\d+)?℃)，\1湿度：(\d+(?:\.\d+)?%)。",value)
    if m and any(".room_env_" in i for i in ids):
        return render_section(m[1]+"温湿度",["温度："+m[2],"湿度："+m[3]])
    m=re.fullmatch(r"卫生间浴霸报告温度：([^。\n]+)（非独立实时室温）。",value)
    if m:
        return "卫生间温度："+m[1]+"\n（浴霸上报，非独立实时室温）"
    value=re.sub(r"入户门锁：状态无法确认；最近一次事件为([^。\n]+)（历史记录，不代表当前状态）。",
                 r"当前状态：未知\n最近记录：\1（不代表当前状态）",value)
    if value.startswith("门锁及窗帘 · 入户门状态\n\n"):
        value=value.replace("门锁及窗帘 · 入户门状态","入户门状态",1)
        m=re.fullmatch(r"入户门状态\n\n入户门：状态无法确认。\n当前状态：未知\n最近记录：([^。\n]+)（不代表当前状态）\n门锁反锁：状态无法确认。\n门锁童锁：状态无法确认。(?:\n\n"+re.escape(COVERAGE_NOTE)+")?",value)
        if m:
            return render_section("入户门状态",["入户门、门锁、反锁、童锁状态均未知","","最近门锁记录："+m[1],"（不代表当前状态）"])
        value=value.replace("当前状态：未知","门锁：状态未知").replace("门锁反锁：","反锁：").replace("门锁童锁：","童锁：")
    if ids=={"home.access.door."+m for m in ("door_all","lock_all","deadbolt_all","childlock_all")}:
        m=re.fullmatch(r"入户门状态\n\n入户门：门锁报告已上锁，未配置独立入户门磁。\n入户门锁：已上锁。\n反锁：(已开启|未开启|已关闭|状态无法确认)。\n童锁：(已开启|未开启|已关闭|状态无法确认)。",value)
        if m:
            return render_section("入户门状态",["入户门锁：已上锁","反锁："+m[1],"童锁："+m[2]])
    if any(i.startswith("home.safety.") for i in ids) or "home.overview.overview_all" in ids:
        value=value.replace("未确认到异常，但部分项目无法核实；数据不可用：","暂未确认到异常\n\n无法确认：")
        value=value.replace("未监测窗户、实时烟雾和燃气泄漏；洗衣机关机时不判断故障。",
                            "未监测：窗户、实时烟雾、燃气泄漏\n洗衣机关机时不判断故障")
        value=value.replace("未监测实时烟雾和燃气泄漏；洗衣机关机时不判断故障。",
                            "未监测：实时烟雾、燃气泄漏\n洗衣机关机时不判断故障")
        value=value.replace("。未监测：","\n未监测：")
        value=value.replace("已监测设备未报告故障。洗衣机提示不代表完整故障诊断，关机时不判断故障。",
                            "已监测设备未报告故障\n洗衣机关机时不判断故障；设备提示不代表完整故障诊断")
        if "home.overview.overview_all" not in ids and len(ids)==1:
            ident=next(iter(ids))
            title={"home.safety.alerts_all":"家庭异常概况","home.safety.safety_all":"安全报警","home.safety.faults_all":"设备故障","home.safety.water_all_all":"水浸检测"}.get(ident)
            if title and not value.startswith(title+"\n"):
                if ident.endswith("water_all_all") and value=="厨房：未检测到浸水\n阳台：未检测到浸水。":
                    value="厨房、阳台均未检测到浸水"
                if title in ("家庭异常概况","安全报警") and value.startswith("暂未确认到异常\n\n无法确认：") and "未监测：" in value:
                    value=value.removesuffix("\n"+COVERAGE_NOTE)
                value=render_section(title,[value])
    if "home.overview.overview_all" in ids:
        value=value.replace("组灯光均已关闭。","组灯具均已关闭")
        value=re.sub(r"(\d+)个有效监测区域平均温度：(-?\d+(?:\.\d+)?℃)。\1个有效监测区域平均湿度：(\d+(?:\.\d+)?%)。",r"平均温度：\2\n平均湿度：\3\n监测区域：\1个",value)
        value=value.replace("已监测家电运行：无；热水器燃烧状态未统计。","正在运行：未确认有设备运行\n热水器燃烧状态未统计")
        value=value.replace("已监测家电运行：","正在运行：")
        value=value.replace("已确认开启或运行的项目：","已开启或运行：")
        if "\n安全及异常\n暂未确认到异常\n\n无法确认：" in value and "未监测：" in value:
            value=value.replace("\n安全及异常\n暂未确认到异常\n\n无法确认：","\n安全及异常\n暂未确认到异常\n无法确认：").removesuffix("\n"+COVERAGE_NOTE)
        # The complete three-room aggregate includes both independent counts;
        # other coverage sizes remain explicit, including partial statistics.
        value=re.sub(r"(?m)^(平均湿度：[^\n]+)\n监测区域：3个$",r"\1",value)
        value=re.sub(r"(?m)^正在运行：未确认有设备运行\n热水器燃烧状态未统计\n已开启或运行：(燃气热水器已开启（不代表燃烧中）)；不含灯光、窗帘。$",r"正在运行：未确认有设备运行\n已开启：燃气热水器（不代表燃烧中）\n不含灯光、窗帘；未统计热水器燃烧状态",value)
    if any(i.startswith("home.battery.") for i in ids):
        if value=="暂无电量低于20%的智能家居设备。":
            return render_section("低电量设备",["暂无电量低于20%的设备"])
        if "home.battery.battery_low_all" in ids:
            m=re.fullmatch(r"(低电量：([^；。\n]+)|暂无确认的低电量设备)(?:[；\n]数据不可用：([^。\n]+))。?(?:\n"+re.escape(COVERAGE_NOTE)+r")?",value)
            if m:
                rows=[]
                if m[2]:
                    for item in m[2].split("、"):
                        part=re.fullmatch(r"([^\d：；。\n]+)(\d+(?:\.\d+)?%)",item)
                        if not part:
                            break
                        rows.append(part[1]+"："+part[2]+"（低电量）")
                    else:
                        if m[3]:
                            rows+=["电量暂不可用："+m[3]]
                        return render_section("低电量设备",rows)
                elif m[3]:
                    return render_section("低电量设备",["暂无确认的低电量设备","电量暂不可用："+m[3]])
        if "home.battery.batteries_all" in ids:
            rows=[re.fullmatch(r"([^：；。\n]+)：(\d+(?:\.\d+)?%|数据不可用)。?",line) for line in value.splitlines()]
            if rows and all(rows) and len({m[1] for m in rows})==len(rows):
                groups={k:[] for k in ("门锁电池","人体传感器","温湿度计","其他传感器")}
                for m in rows:
                    name,amount=m[1],m[2]
                    group="其他传感器"
                    if name.startswith("门锁") and name.endswith("电池"):
                        group="门锁电池";name=name.removeprefix("门锁")
                    elif name.endswith("人体传感器"):
                        group="人体传感器";name=name.removesuffix("人体传感器")
                    elif name.endswith("温湿度计"):
                        group="温湿度计";name=name.removesuffix("温湿度计")
                    hint="（低电量）" if amount.endswith("%") and float(amount[:-1])<20 else ""
                    groups[group].append(name+"："+amount.replace("数据不可用","暂不可用")+hint)
                lines=["\n".join([group,*items]) for group,items in groups.items() if items]
                return render_section("全部设备电量",["\n\n".join(lines)])
    value=re.sub(r"^马桶盖：(打开|关闭)。$",r"马桶盖：已\1",value)
    if value=="燃气热水器：已开启（不代表燃烧中）。":
        return value.removesuffix("。")
    return value

def _washer_program(value):
    return "速洗" if value=="速洗/快速洗" else value

def _washer_active_scene(value,ids):
    """Known presentation contracts only; conflicting snapshots stay visible."""
    head,sep,body=value.partition("\n\n")
    if not sep:
        return None
    prefix="appliance.washer."
    metrics={i.removeprefix(prefix) for i in ids}
    lines=body.splitlines()
    if head=="海尔洗衣机 · 当前洗衣进度" and {"status","power"}<=metrics<= {"status","power","program","phase","remaining"}:
        a=re.fullmatch(r"(正在运行|已暂停|预约等待|已完成|待机)(?:，程序：([^。\n]+))?。",lines[0]) if lines else None
        if not a:
            return None
        status=a[1];program=a[2];phase=None;remaining=None;time_label=None
        power_seen=False;program_seen=False;status_seen=False
        for line in lines[1:]:
            p=re.fullmatch(r"(当前选定程序|设备报告程序)：([^。\n]+)。",line)
            h=re.fullmatch(r"洗涤阶段：([^。\n]+)。",line)
            t=re.fullmatch(re.escape(status)+r"，(设备报告剩余时间|预约剩余时间)：([^。\n]+)。",line)
            if p and not program_seen:
                if "program" not in metrics or (program is not None and program!=p[2]):
                    return None
                program=p[2];program_seen=True
            elif h and phase is None and "phase" in metrics:
                phase=h[1]
            elif t and remaining is None and "remaining" in metrics:
                if (status=="预约等待")!=(t[1]=="预约剩余时间") or status not in ("正在运行","已暂停","预约等待"):
                    return None
                time_label="预约剩余时间" if status=="预约等待" else "剩余时间"
                remaining=t[2]
            elif line=="已开机。" and not power_seen:
                power_seen=True
            elif line==status+"。" and not status_seen:
                status_seen=True
            else:
                return None
        # A claimed active/finished state and a power-off or abnormal line
        # are never compressed. A missing field is not filled in.
        if not power_seen:
            return None
        result=["运行状态："+{"正在运行":"运行中","预约等待":"预约等待中","已完成":"已完成","已暂停":"已暂停","待机":"待机"}[status]]
        if program is not None:
            result.append(("选定程序：" if status=="待机" else "洗涤程序：")+_washer_program(program))
        if phase is not None:
            result.append("当前阶段："+phase)
        if remaining is not None:
            result.append(time_label+"："+remaining)
        return render_section(head,result)
    specs={
        "海尔洗衣机 · 洗涤参数":({"temp","spin","rinse"},(
            ("设定洗涤水温","设定水温",{"未加热设置":"不加热"}),
            ("设定脱水转速","脱水转速",{}),("剩余漂洗","剩余漂洗",{}))),
        "海尔洗衣机 · 筒门及锁状态":({"door","lock","child"},(
            ("筒门","筒门",{"打开":"已打开","关闭":"已关闭"}),("筒门锁","筒门锁",{}),("童锁","童锁",{}))),
        "海尔洗衣机 · 洗涤剂余量":({"detergent","softener"},(
            ("洗涤剂余量","洗涤剂",{"有":"有剩余"}),("柔顺剂余量","柔顺剂",{"有":"有剩余"}))),
    }
    if head in specs and metrics==specs[head][0]:
        rules=specs[head][1]
        if len(lines)==len(rules):
            result=[]
            for line,(old,new,mapping) in zip(lines,rules):
                m=re.fullmatch(re.escape(old)+r"：([^。\n]+)。",line)
                if not m:
                    break
                result.append(new+"："+mapping.get(m[1],m[1]))
            else:
                return render_section(head,result)
    if head=="海尔洗衣机 · 用水用电统计" and metrics=={"water","energy","totalwater","totalenergy","cycles"}:
        m=re.fullmatch(r"本次周期用水：([^。\n]+)。\n本次周期用电：([^。\n]+)。\n设备报告累计用水：([^。\n]+)。\n设备报告累计用电：([^。\n]+)。\n设备报告累计洗涤周期：([^。\n]+)。",body)
        if m:
            return render_section(head,["本次洗衣","用水量："+m[1],"用电量："+m[2],"","累计统计","用水量："+m[3],"用电量："+m[4],"洗涤次数："+m[5]])
    return None

def _whole_number(value):
    # Preserve the measurement; only remove a zero fractional part in a
    # recognized appliance field (not account currency or arbitrary text).
    return re.sub(r"^(-?\d+)\.0+(℃|%|分钟|转/分钟|次|升)?$",r"\1\2",value)

def _ac_active_fields(line):
    m=re.fullmatch(r"已开启，([^，。\n]+)模式，设定温度([^，。\n]+)，风速([^，。\n]+)。",line)
    return m.groups() if m else None

def _ac_scene(value,ids):
    head,sep,body=value.partition("\n\n")
    if not sep: return None
    # Match complete device blocks and agreeing duplicate target readings.
    if head=="空调 · 全部空调" and all(i.startswith("appliance.ac.all.") for i in ids):
        blocks=body.split("\n\n")
        count=re.fullmatch(r"家里已确认开启的空调有([012])台。",blocks[0])
        if not count or len(blocks)!=3: return None
        result=[];on=0
        for block,name in zip(blocks[1:],("主卧空调","次卧空调")):
            lines=block.splitlines()
            if not lines or lines[0]!=name: return None
            if len(lines)==4 and lines[1]=="状态：已关闭" and lines[3]=="当前无运行参数，设备报告室温可能未实时刷新。":
                t=re.fullmatch(r"设备报告室温：(-?\d+(?:\.\d+)?℃)",lines[2])
                if not t: return None
                result+=["",name,"状态：已关闭","最近上报室温："+_whole_number(t[1])]
            elif len(lines)==4:
                a=_ac_active_fields(lines[1])
                t=re.fullmatch(r"设备报告室温：(-?\d+(?:\.\d+)?℃)。",lines[2])
                target=re.fullmatch(r"设定温度：([^。\n]+)。",lines[3])
                if not a or not t or not target or target[1]!=a[1]: return None
                on+=1
                result+=["",name,"状态：已开启","运行模式："+a[0],"室温："+_whole_number(t[1]),"设定温度："+_whole_number(a[1]),"风速："+a[2]]
            else: return None
        return render_section("全部空调 · 已开启："+count[1]+"台",result[1:]) if on==int(count[1]) else None
    title=re.fullmatch(r"(主卧空调|次卧空调) · (运行状态|运行参数)",head)
    if not title: return None
    lines=body.splitlines()
    a=_ac_active_fields(lines[0]) if lines else None
    if not a: return None
    mode,target,fan=a
    fields={}
    for line in lines[1:]:
        m=re.fullmatch(r"(设备报告室温|运行模式|实际运行状态|设定温度|风速|扫风|预设模式)：([^。\n]+)。",line)
        if not m or m[1] in fields: return None
        fields[m[1]]=m[2]
    if title[2]=="运行状态" and set(fields)=={"设备报告室温","运行模式","实际运行状态","设定温度"} and fields["运行模式"]==mode and fields["设定温度"]==target:
        return render_section(head,["状态：已开启","运行模式："+mode,"实际运行："+fields["实际运行状态"],"室温："+fields["设备报告室温"],"设定温度："+target,"风速："+fan])
    if title[2]=="运行参数" and set(fields)=={"设定温度","风速","扫风","预设模式"} and fields["设定温度"]==target and fields["风速"]==fan:
        return render_section(head,["设定温度："+target,"风速："+fan,"扫风："+fields["扫风"],"预设模式："+fields["预设模式"]])
    return None

def _airer_scene(value,ids):
    if ids!={"appliance.airer."+m for m in ("status","position","limits","light","fault")}:
        return None
    head,sep,body=value.partition("\n\n")
    if not sep or head!="米家晾衣机": return None
    lines=body.splitlines()
    if len(lines)!=5: return None
    pos=re.fullmatch(r"最近上报位置：(\d+(?:\.\d+)?%)。",lines[1])
    limits=re.fullmatch(r"行程限位：上限位(\d+(?:\.\d+)?%)，下限位(\d+(?:\.\d+)?%)。",lines[2])
    light=re.fullmatch(r"照明：(已开启|已关闭|数据不可用|状态未知)。",lines[3])
    fault=re.fullmatch(r"故障：([^。\n]+)。",lines[4])
    if not (pos and limits and light and fault): return None
    status=lines[0];out=[]
    m=re.fullmatch(r"已(升至设置的上限位|降至设置的下限位)（(\d+(?:\.\d+)?%)），电机已停止。",status)
    if m:
        if not m[2]==pos[1]==limits[1 if m[1].startswith("升") else 2]: return None
    elif status=="已停止。":
        pass
    elif re.fullmatch(r"最近上报位置(\d+(?:\.\d+)?%)，停止状态暂无法确认。",status):
        m=re.fullmatch(r"最近上报位置(\d+(?:\.\d+)?%)，停止状态暂无法确认。",status)
        if m[1]!=pos[1]: return None
        out.append("停止状态暂无法确认")
    elif status in ("正在上升。","正在下降。","正在移动。","停止状态暂无法确认。"):
        out.append(status.removesuffix("。"))
    elif status.startswith("报告故障："):
        # Retain fault and any movement uncertainty, even with a valid position.
        out.append(status.removesuffix("。"))
    else:
        return None
    out+=["位置："+_whole_number(pos[1]),"照明："+light[1]]
    if fault[1]!="设备未报告故障": out.append("故障："+fault[1])
    return render_section(head,out)

def _appliance_style(value,ids):
    # The old scene composer recognizes branded display names, while newly
    # confirmed default bindings may use the short role name. Only normalize
    # a homogeneous, known scene prefix and only keep a successful rewrite.
    head,sep,body=value.partition("\n\n")
    if sep:
        for family,heading,short in (("washer","海尔洗衣机 · ","洗衣机"),
                ("bath","米家浴霸 · ","浴霸"),("purifier","米家净水器 · ","净水器"),
                ("airer","米家晾衣机","晾衣机")):
            if (head.startswith(heading) if family!="airer" else head==heading) and all(i.startswith("appliance."+family+".") for i in ids):
                lines=body.splitlines()
                if lines and all(line.startswith(short) for line in lines):
                    normalized=head+sep+"\n".join(line[len(short):].lstrip("：:") for line in lines)
                    # The composer also splits the four independent bath functions.
                    if family=="bath" and head.endswith(" · 当前运行状态"):
                        normalized=normalized.replace("，暖风","\n暖风").replace("，换气","\n换气").replace("，吹风","\n吹风").replace("吹风已关闭。\n","吹风已关闭\n").replace("吹风已开启。\n","吹风已开启\n")
                    if family=="airer":
                        rows=normalized.splitlines()
                        m=re.fullmatch(r"([^，。\n]+)，最近上报位置(\d+(?:\.\d+)?)%。",rows[2]) if len(rows)==7 else None
                        p=re.fullmatch(r"最近上报位置：(\d+(?:\.\d+)?)%。",rows[3]) if m else None
                        if m and p and m[2]==p[1]:
                            rows[2]=m[1]+"。"
                            normalized="\n".join(rows)
                    polished=_appliance_style_exact(normalized,ids)
                    if polished!=normalized:
                        return polished
                break
    return _appliance_style_exact(value,ids)

def _appliance_style_exact(value,ids):
    head,sep,body=value.partition("\n\n")
    if all(i.startswith("appliance.washer.") for i in ids):
        active=_washer_active_scene(value,ids)
        if active is not None:
            return active
        if ids=={"appliance.washer.fault"}:
            m=re.fullmatch(r"(?:海尔洗衣机|洗衣机)设备提示：(洗涤剂|柔顺剂)用完。",value)
            if m:
                return render_section("海尔洗衣机 · 故障及提醒",[m[1]+"已用完"])
        if value=="海尔洗衣机已关机，无法确认当前数据。" and ids=={"appliance.washer.fault"}:
            return "海尔洗衣机：已关机\n关机时无法确认故障状态"
        if head=="海尔洗衣机 · 当前洗衣进度":
            if body in ("已关机。","已开机。","待机。"):
                return "海尔洗衣机："+body.removesuffix("。")
            # When present, derive phase and duration from matching source
            # lines. Contradictory or abnormal data is left uncollapsed.
            raw=body.splitlines()
            a=re.fullmatch(r"(正在运行|已暂停|预约等待|已完成)(?:，程序：([^。\n]+))?。",raw[0]) if raw else None
            if a:
                status={"正在运行":"运行中","已暂停":"已暂停","预约等待":"预约等待中","已完成":"洗衣已完成"}[a[1]]
                result=[];unknown=[]
                if a[2]: result.append("洗衣程序："+a[2])
                for line in raw[1:]:
                    m=re.fullmatch(r"洗涤阶段：([^。\n]+)。",line)
                    n=re.fullmatch(re.escape(a[1])+r"，(设备报告剩余时间|预约剩余时间)：([^。\n]+)。",line)
                    if m: result.append("当前阶段："+m[1])
                    elif n: result.append(("预约剩余：" if n[1]=="预约剩余时间" else "预计剩余：")+n[2])
                    elif line in ("已开机。",a[1]+"。"): continue
                    else: unknown.append(line)
                if not unknown:
                    return render_section("海尔洗衣机："+status,result) if result else "海尔洗衣机："+status
        labels={"洗涤参数":"洗涤参数暂不可用","筒门及锁状态":"筒门及锁状态暂无法确认","洗涤剂余量":"洗涤剂、柔顺剂余量暂无法确认"}
        if head.startswith("海尔洗衣机 · ") and body=="已关机，无法确认当前数据。":
            label=labels.get(head.split(" · ",1)[1])
            if label:
                return "海尔洗衣机：已关机\n"+label
        if head=="海尔洗衣机 · 用水用电统计":
            m=re.fullmatch(r"已关机，无法确认当前数据。\n设备报告累计用水：([^。\n]+)。\n设备报告累计用电：([^。\n]+)。\n设备报告累计洗涤周期：([^。\n]+)。",body)
            if m:
                return render_section("海尔洗衣机用水用电统计",["已关机，本次周期数据暂不可用","","设备累计用水："+m[1],"设备累计用电："+m[2],"累计洗涤周期："+m[3]])
        m=re.fullmatch(r"海尔洗衣机正在运行([^。；，\n]+)程序，目前处于([^。；，\n]+)阶段，设备报告剩余([^。\n]+)。",value)
        if m:
            return render_section("海尔洗衣机：运行中",["洗衣程序："+m[1],"当前阶段："+m[2],"预计剩余："+m[3]])
    if all(i.startswith("appliance.ac.") for i in ids):
        active=_ac_scene(value,ids)
        if active is not None: return active
        m=re.fullmatch(r"空调 · 全部空调\n\n家里已确认开启的空调有0台。\n\n主卧空调\n状态：已关闭\n设备报告室温：(-?\d+(?:\.\d+)?℃)\n\n次卧空调\n状态：已关闭\n设备报告室温：(-?\d+(?:\.\d+)?℃)\n\n空调关闭时无当前运行参数，设备报告室温可能未实时刷新。",value)
        if m:
            return render_section("全部空调 · 均已关闭",["主卧："+m[1],"次卧："+m[2],"（最近上报室温）"])
        m=re.fullmatch(r"(主卧空调|次卧空调) · 运行状态\n\n已关闭。\n设备报告室温：([^。\n]+)（空调已关闭，读数可能未实时刷新）。",value)
        if m:
            return m[1]+"：已关闭\n最近上报室温："+m[2]
        m=re.fullmatch(r"(主卧空调|次卧空调) · 运行参数\n\n已关闭。",value)
        if m:
            return m[1]+"：已关闭"
        if len(ids)==1 and next(iter(ids)).endswith(".temp"):
            m=re.fullmatch(r"(主卧空调|次卧空调)设备报告室温：(-?\d+(?:\.\d+)?℃)（空调已关闭，读数可能未实时刷新）。",value)
            if m: return m[1]+"最近上报室温："+m[2]
    if all(i.startswith("appliance.bath.") for i in ids):
        if head=="米家浴霸 · 取暖及温度":
            m=re.fullmatch(r"暖风：已关闭。\n暖风档位：未运行。\n设备报告温度：(-?\d+(?:\.\d+)?℃)（非独立实时室温）。\n取暖设定温度：暖风未开启。\n\n覆盖限制适用于：浴霸当前温度是多少；浴霸设定温度是多少。\n"+re.escape(COVERAGE_NOTE),body)
            if m:
                return render_section("浴霸取暖及温度",["暖风：已关闭","设备温度："+m[1],"","温度为浴霸上报值，非独立实时室温"])
        if head=="米家浴霸 · 通风及吹风" and body=="换气：已关闭。\n换气档位：未运行。\n吹风：已关闭。\n吹风档位：未运行。\n"+COVERAGE_NOTE:
            return render_section("浴霸通风及吹风",["换气、吹风均已关闭"])
        if head=="米家浴霸 · 当前运行状态" and body=="照明已关闭\n暖风已关闭\n换气已关闭\n吹风已关闭\n设备报告模式：待机。":
            return render_section("米家浴霸：待机",["照明、暖风、换气、吹风均已关闭"])
        if head=="米家浴霸 · 当前运行状态":
            m=re.fullmatch(r"照明(已开启|已关闭|状态未知|数据不可用)\n暖风(已开启|已关闭|状态未知|数据不可用)\n换气(已开启|已关闭|状态未知|数据不可用)\n吹风(已开启|已关闭|状态未知|数据不可用)\n设备报告模式：([^。\n]+)。",body)
            if m:
                return render_section(head,[k+"："+m[i] for i,k in enumerate(("照明","暖风","换气","吹风"),1)]+["模式："+m[5]])
        if head=="米家浴霸 · 杀菌状态":
            m=re.fullmatch(r"杀菌状态：杀菌进行中。\n杀菌剩余时间：([^。\n]+)。",body)
            if m: return render_section("浴霸杀菌状态",["状态：杀菌中","剩余时间："+_whole_number(m[1])])
        if head=="米家浴霸 · 延时关闭":
            m=re.fullmatch(r"照明延时关闭：(未启用|\d+(?:\.\d+)?分钟后关闭（设备报告）)。\n浴霸延时关闭：(未启用|\d+(?:\.\d+)?分钟后关闭（设备报告）)。",body)
            if m and (m[1],m[2])!=("未启用","未启用"):
                return render_section("浴霸延时关闭",["照明："+m[1].removesuffix("（设备报告）"),"浴霸："+m[2].removesuffix("（设备报告）")])
        for label in ("暖风","换气","吹风"):
            value=value.replace(label+"：已关闭。\n"+label+"档位：未运行。",label+"：已关闭。")
        if head=="米家浴霸 · 取暖及温度":
            value=value.replace(head,"浴霸取暖及温度",1).replace("取暖设定温度：暖风未开启。","")
            value=value.replace("设备报告温度：","设备温度：").replace("（非独立实时室温）。","（浴霸上报，非独立实时室温）")
        if head=="米家浴霸 · 通风及吹风":
            value=value.replace(head,"浴霸通风及吹风",1).replace("换气：已关闭。\n吹风：已关闭。","换气、吹风均已关闭")
        if value=="米家浴霸 · 杀菌状态\n\n杀菌状态：待机。\n杀菌剩余时间：当前未在杀菌。":
            return "浴霸杀菌：待机"
        if value=="米家浴霸 · 延时关闭\n\n照明延时关闭：未启用。\n浴霸延时关闭：未启用。":
            return render_section("浴霸延时关闭",["照明、浴霸均未启用延时关闭"])
    if all(i.startswith("appliance.airer.") for i in ids):
        concise=_airer_scene(value,ids)
        if concise is not None: return concise
        m=re.fullmatch(r"米家晾衣机\n\n已升至设置的上限位（(\d+(?:\.\d+)?%)），电机已停止。\n最近上报位置：(\d+(?:\.\d+)?%)。\n行程限位：上限位(\d+(?:\.\d+)?%)，下限位(\d+(?:\.\d+)?%)。\n照明：(已关闭|已开启)。\n故障：设备未报告故障。",value)
        if m and m[1]==m[2]==m[3]:
            return render_section("米家晾衣机",["位置："+m[2],"照明："+m[5]])
    if all(i.startswith("appliance.fan.") for i in ids):
        m=re.fullmatch(r"餐厅风扇\n\n已开启，风速([^，。\n]+)，模式([^，。\n]+)。\n照明：(已关闭|已开启)。\n风速：([^。\n]+)。\n运行模式：([^。\n]+)。\n自然风场景：([^。\n]+)。",value)
        if m and m[1]==m[4] and m[2]==m[5]:
            rows=["风扇：已开启","风速："+_whole_number(m[1]),"运行模式："+m[2],"照明："+m[3]]
            if m[2]=="自然风" or m[6]!="未处于自然风模式": rows.append("自然风场景："+m[6])
            return render_section("餐厅风扇",rows)
        m=re.fullmatch(r"餐厅风扇\n\n(已关闭|已开启)。\n照明：(已关闭|已开启)。",value)
        if m:
            return render_section("餐厅风扇",["风扇："+m[1],"照明："+m[2]])
    if all(i.startswith("appliance.purifier.") for i in ids):
        if head=="米家净水器 · 当前运行状态":
            m=re.fullmatch(r"(待机中|净水中)。\n假期模式：([^。\n]+)。\n出水模式：([^。\n]+)。",body)
            if m:
                return "米家净水器："+("待机" if m[1]=="待机中" else m[1])+"\n假期模式："+m[2]+"\n出水模式："+m[3]
        if head=="米家净水器 · 滤芯健康":
            value=value.replace(head,"净水器滤芯健康",1)
            value=re.sub(r"(?m)^(PPC|RO)滤芯：剩余(\d+(?:\.\d+)?)%，设备估计剩余(\d+)天$",r"\1滤芯：剩余\2%（预计\3天）",value)
            # A threshold conclusion is redundant only next to the exact
            # measured lifespan. Never drop a warning or an unknown state.
            value=re.sub(r"(?m)^(PPC|RO)(滤芯：剩余\d+(?:\.\d+)?%（预计\d+天）)\n当前未达更换提醒阈值$",r"\1\2",value)
        if head=="米家净水器 · 最近制水记录":
            m=re.fullmatch(r"最近上报制水量：([^。\n]+)。\n最近上报制水时间：([^。\n]+)。",body)
            if m:
                return render_section("净水器最近制水记录",["制水量："+m[1],"制水耗时："+m[2],"（最近上报记录）"])
        if head=="米家净水器 · 水质及水温":
            m=re.fullmatch(r"设备报告出水TDS：([^。\n]+)（TDS不能单独判断饮水安全）。\n设备报告水温：([^。\n]+)。",body)
            if m:
                return render_section("净水器水质及水温",["出水TDS："+(m[1].split(".")[0] if re.fullmatch(r"\d+\.0+",m[1]) else m[1]),"水温："+m[2],"（设备上报；TDS不能单独判断饮水安全）"])
    if len(ids)==1 and next(iter(ids)).endswith(".fault"):
        m=re.fullmatch(r"(米家浴霸|米家净水器|米家晾衣机|海尔洗衣机)故障：设备未报告故障。",value)
        if m:
            return m[1]+"：未报告故障"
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
        return _gas_entered_tiers(_gas_unavailable_style(_utility_style(value,ids,presentation or {},now),ids),ids)
    if families=={"lights"}:
        return _lights_style(value,ids)
    if families=={"home"}:
        return _home_style(value,ids,presentation or {})
    if families=={"appliance"}:
        return _appliance_style(value,ids)
    return value


def polish_local_reply(value,query=""):
    # Exact local messages only. Never rewrite AI replies, errors, menus,
    # parameter protocols, or attempt to classify an unmatched query here.
    if value=="查询日期无效，请检查年月日。":
        m=re.search(r"\d{4}年(\d{1,2})月",query or "")
        if m and not 1<=int(m[1])<=12:
            return "月份无效，请重新输入。"
    return {
        "查询上下文已失效，请补充查询对象，或发送 help。":"请重新说明要查询的内容，或发送 help 查看菜单。",
        "请补充查询对象或账期，当前没有足够的本地查询上下文。":"请说明要查询的对象或账期。",
        "查询日期无效，请检查年月日。":"日期无效，请重新输入。",
        "查询日期无效：不能查询未来日期。":"暂不支持查询未来日期。",
        "查询存在歧义，请明确查询对象及指标。":"请明确要查询的对象及指标。",
        "这条家庭实时查询尚未匹配已注册的查询能力，无法确认实际数据。请明确设备、账户和查询项目，或发送 help。":"暂不支持该查询。\n发送 help 查看支持的查询项目。",
        "Nexora 仅支持只读查询，不执行设备控制。":"Nexora 目前仅支持查询，暂不支持设备控制。",
    }.get(value,value)
