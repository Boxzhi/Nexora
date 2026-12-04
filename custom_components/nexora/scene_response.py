"""Scene presentation only; original intent speech remains authoritative.

Recognized contracts may remove repeated labels, never invent numbers or
change data coverage. Unfamiliar, conflicting and incomplete replies retain
their original wording, and failures remain attributed to the member.
"""
import re
from .reply_format import render_section
from .utility_response import summary_rows
from .home_response import presence_overview, environment_overview

GOOD={"ok","partial_data","data_gap","state_limit","capability_limit"}
MONEY=r"-?\d+(?:\.\d+)?元"
QUANTITY=r"-?\d+(?:\.\d+)?(?:度|吨|立方米|元)"
OWNER=r"(?P<owner>[^：:。；\n]{1,70}?)"
MONTH=re.compile(OWNER+r"(?P<period>\d{4}年\d{1,2}月)(?:账单)?(?P<metric>用电量|电费|用水量|水费|用气量|燃气费)：(?P<value>"+QUANTITY+r")(?P<qual>（[^）\n]+）)?。")
YEAR=re.compile(OWNER+r"(?P<period>\d{4}年)账单累计(?P<metric>用电量|电费|用水量|水费|用气量|燃气费)：(?P<value>"+QUANTITY+r")(?P<qual>（[^）\n]+）)?。")
DEVICE_NAMES={"w":"海尔洗衣机","m":"主卧空调","s":"次卧空调","b":"米家浴霸","a":"米家晾衣机","f":"餐厅风扇","p":"米家净水器"}
LIGHT_NAMES={"all":"全屋","ke_ting":"客厅","can_ting":"餐厅","zhu_wo":"主卧","ci_wo":"次卧","er_tong_fang":"儿童房","xuan_guan":"玄关","guo_dao":"过道","chu_fang":"厨房","wei_sheng_jian":"卫生间","yang_tai":"阳台"}
PAYMENT_LABELS={
    "last_pay":("最近缴费金额","缴费金额"),
    "last_pay_date":("最近缴费时间","缴费时间"),
    "last_pay_channel":("最近缴费渠道","缴费渠道"),
    "year_pay":("年度燃气缴费金额","累计缴费"),
    "year_pay_count":("年度缴费次数","缴费次数"),
    "payment_update":("缴费历史更新时间","数据更新时间"),
}

def _bill_pair(plan,rows):
    month=".monthly." in plan.menu_scene
    year=".annual." in plan.menu_scene
    if not (month or year) or len(rows)!=2 or any(kind not in {"ok","partial_data"} for step,kind,text in rows):
        return None
    a,b=rows
    ka,kb=a[0].key,b[0].key
    if (ka.family,ka.target,ka.account,ka.period,a[0].params)!=(kb.family,kb.target,kb.account,kb.period,b[0].params):
        return None
    pattern=MONTH if month else YEAR
    x,y=pattern.fullmatch(a[2]),pattern.fullmatch(b[2])
    if not x or not y or any(x[k]!=y[k] for k in ("owner","period","qual")):
        return None
    if ka.family!="utility" or (x["metric"],y["metric"])!={"e":("用电量","电费"),"w":("用水量","水费"),"g":("用气量","燃气费")}.get(ka.target):
        return None
    if not x["value"].endswith({"用电量":"度","用水量":"吨","用气量":"立方米"}[x["metric"]]) or not y["value"].endswith("元"):
        return None
    heading=x["owner"]+" · "+x["period"]+("账单" if month else "度账单累计")
    lines=[heading,"",x["metric"]+"："+x["value"],y["metric"]+"："+y["value"]]
    if x["qual"]:
        lines.extend(("",x["qual"]))
    return "\n".join(lines)

def _latest_electric_bill(plan,rows):
    # Only merge the two registered metrics of the same account and the
    # same verified calendar month; preserve conflicting/partial replies.
    match=re.fullmatch(r"scene\.utility\.electric\.([jl])\.latest",plan.menu_scene)
    if not match or len(rows)!=2:
        return None
    fields={}
    for step,kind,text in rows:
        k=step.key
        if (kind!="ok" or (k.family,k.target,k.account)!=("utility","e",match[1])
                or step.params or k.metric in fields):
            return None
        metric={"latest_usage":("用电量",r"\d+(?:\.\d+)?度"),
                "latest_cost":("电费",MONEY)}.get(k.metric)
        if not metric:
            return None
        label,pattern=metric
        m=re.fullmatch(OWNER+r"最新月度"+label+r"：(?P<value>"+pattern+r")（账单月份：(?P<period>\d{4}-(?:0[1-9]|1[0-2]))）。",text)
        if not m:
            return None
        fields[k.metric]=(m["owner"],m["period"],label+"："+m["value"])
    if set(fields)!={"latest_usage","latest_cost"}:
        return None
    a,b=fields["latest_usage"],fields["latest_cost"]
    if a[:2]!=b[:2]:
        return None
    return render_section(a[0]+" · 最新月度账单",["账单月份："+a[1],a[2],b[2]])

def _latest_bill(scene,rows):
    """Merge the repeated period only for consistent, verified latest-bill speech."""
    config={
        "scene.utility.water.bill":("w","抚州公用水务",{
            "latest_usage":("本期用水量",r"\d+(?:\.\d+)?吨",True),
            "latest_cost":("本期水费",MONEY,True),
            "read":("最近抄表日期",r"\d{4}-\d{2}-\d{2}",False),
            "meter":("本期表读数",r"\d+(?:\.\d+)?立方米",True),
        }),
        "scene.utility.gas.bill":("g","华润燃气",{
            "latest_usage":("本期用气量",r"\d+(?:\.\d+)?立方米",True),
            "latest_cost":("本期燃气账单",MONEY,True),
            "prior_usage":("上期用气量",r"\d+(?:\.\d+)?立方米（抄表日期：\d{4}-\d{2}-\d{2}）",False),
            "read":("最近抄表日期",r"\d{4}-\d{2}-\d{2}",False),
            "meter":("本期表读数",r"\d+(?:\.\d+)?立方米",True),
            "settlement":("本期结算状态",r"[^。；（）\n]+",True),
            "year_usage":("本年累计用气量",r"\d+(?:\.\d+)?立方米",False),
        }),
    }.get(scene)
    if not config:
        return None
    target,owner,fields=config
    if len(rows)!=len(fields) or {step.key.metric for step,_,_ in rows}!=set(fields):
        return None
    period=set()
    values={}
    for step,kind,text in rows:
        if kind!="ok" or step.key.family!="utility" or step.key.target!=target or step.params:
            return None
        metric=step.key.metric
        label,pattern,has_period=fields[metric]
        suffix=r"（账单月份：(\d{4}-?(?:0[1-9]|1[0-2]))）" if has_period else ""
        match=re.fullmatch(re.escape(owner+label+"：")+"("+pattern+")"+suffix+r"。",text)
        if not match:
            return None
        if has_period:
            period.add(match[2].replace("-",""))
        values[metric]=label+"："+match[1]
    if len(period)!=1:
        return None
    ym=next(iter(period))
    lines=["账单月份："+ym[:4]+"-"+ym[4:],values["latest_usage"],values["latest_cost"]]
    if "settlement" in values:
        lines.append(values["settlement"])
    lines.extend(("",values["read"],values["meter"]))
    if "prior_usage" in values:
        lines.extend(("",values["prior_usage"],values["year_usage"]))
    return owner+" · 本期账单",lines

def _payment(rows):
    lines=[]
    for step,kind,text in rows:
        names=PAYMENT_LABELS.get(step.key.metric)
        if kind in GOOD and names and step.key.family=="utility" and step.key.target=="g":
            match=re.fullmatch(r"华润燃气"+re.escape(names[0])+r"：([^。\n]+)。",text)
            if match:
                text=names[1]+"："+match[1]
        lines.append(text)
    return lines

def _tier(rows):
    # Retain conflicting or missing values verbatim. A quota is never
    # substituted for prepaid gas or the actual remaining physical amount.
    actual={}
    for step,kind,text in rows:
        m=re.fullmatch(r"华润燃气第([12])阶梯剩余气量：(\d+(?:\.\d+)?)立方米。",text)
        if kind=="ok" and m and step.key.metric=="tier"+m[1]+"_remaining":
            actual[m[1]]=m[2]
    lines=[]
    group=None
    for step,kind,text in rows:
        if step.key.metric=="tier":
            m=re.fullmatch(r"华润燃气按最近阶梯数据处于第([123])阶梯；第一阶梯剩余(\d+(?:\.\d+)?)立方米，第二阶梯剩余(\d+(?:\.\d+)?)立方米。",text)
            if kind=="ok" and m and actual=={"1":m[2],"2":m[3]}:
                text="按最近阶梯数据处于第"+m[1]+"阶梯。"
            lines.append(text)
            continue
        m=re.fullmatch(r"tier([123])_(price|used|remaining|limit)",step.key.metric)
        if m and step.key.family=="utility" and step.key.target=="g":
            if group!=m[1]:
                group=m[1]
                lines.extend(("",("第一","第二","第三")[int(group)-1]+"阶梯"))
            label={"price":"气价","used":"周期累计已用","remaining":"剩余气量","limit":"总额度"}[m[2]]
            x=re.fullmatch(r"华润燃气第"+group+r"阶梯"+label+r"：([^。\n]+)。",text)
            if kind in GOOD and x:
                text=label+"："+x[1]
        lines.append(text)
    return lines

def _scoped_lights(rows):
    # Zero counts are only inferred from an explicit all-on/all-off reply
    # corroborated by the same room's total and opposite list.
    evidence={}
    for step,kind,text in rows:
        name=LIGHT_NAMES.get(step.key.target)
        if kind!="ok" or not name or step.key.family!="lights":
            continue
        metric=step.key.metric
        if metric=="total":
            m=re.fullmatch(re.escape(name)+r"共有(\d+)组灯具。",text)
        elif metric in {"list_on","list_off"}:
            verb="开启" if metric=="list_on" else "关闭"
            m=re.fullmatch(re.escape(name)+r"当前有(\d+)组灯具"+verb+r"：([^。\n]+)。",text)
        else:
            m=None
        if m:
            evidence[(step.key.target,metric)]=int(m[1])
    lines=[]
    normal_offline=set()
    normal_abnormal=set()
    for step,kind,text in rows:
        name=LIGHT_NAMES.get(step.key.target)
        if kind=="ok" and name and step.key.family=="lights":
            if step.key.metric=="offline" and text==name+"暂未检测到不可用灯具。":
                normal_offline.add(step.key.target)
            if step.key.metric=="abnormal" and text==name+"所有灯具状态正常。":
                normal_abnormal.add(step.key.target)
    combined=normal_offline & normal_abnormal
    for step,kind,text in rows:
        name=LIGHT_NAMES.get(step.key.target)
        metric=step.key.metric
        if kind=="ok" and name and step.key.family=="lights":
            if metric=="total":
                x=re.fullmatch(re.escape(name)+r"共有(\d+)组灯具。",text)
                if x:
                    text="灯具总数："+x[1]+"组"
            elif metric in {"list_on","list_off"}:
                verb="开启" if metric=="list_on" else "关闭"
                opposite="关闭" if metric=="list_on" else "开启"
                other="list_off" if metric=="list_on" else "list_on"
                x=re.fullmatch(re.escape(name)+r"当前有(\d+)组灯具"+verb+r"：([^。\n]+)。",text)
                if x:
                    text="已"+verb+"："+x[1]+"组（"+x[2]+"）"
                else:
                    x=re.fullmatch(re.escape(name)+r"(\d+)组灯具均已"+opposite+r"。",text)
                    if x and int(x[1])>0 and int(x[1])==evidence.get((step.key.target,"total"))==evidence.get((step.key.target,other)):
                        text="已"+verb+"：0组"
            elif metric=="offline" and text==name+"暂未检测到不可用灯具。":
                text=("灯光异常：暂未检测到不可用灯具，所有灯具状态正常。" if step.key.target in combined else "离线检查：暂未检测到不可用灯具。")
            elif metric=="abnormal" and step.key.target in combined and text==name+"所有灯具状态正常。":
                continue
        lines.append(text)
    return lines

def _light_list_lines(lines):
    """Wrap long verified fixture lists in source order; keep all names."""
    result=[]
    for line in lines:
        match=re.fullmatch(r"(已开启|已关闭)：(\d+)组（([^()\n（）]+)）",line)
        names=match[3].split("、") if match else []
        if not match or len(names)<5 or len(names)!=int(match[2]) or any(not n.strip() for n in names):
            result.append(line)
            continue
        result.extend((match[1]+"："+match[2]+"组","",match[1]+"灯具："))
        result.extend("、".join(names[i:i+3]) for i in range(0,len(names),3))
        result.append("")
    # Remove trailing separators only; the following business group retains
    # its own blank line when one was inserted.
    while result and result[-1]=="":
        result.pop()
    return result

def _fixture(plan,rows):
    # Match the source's confirmed display name only within the same
    # registered fixture; two known labels differ from menu names.
    name=None
    state=None
    targets={s.key.target for s,_,_ in rows}
    if len(targets)!=1:
        return plan.title,[text for _,_,text in rows]
    target=next(iter(targets))
    for step,kind,text in rows:
        if step.key.metric=="single_state" and kind=="ok":
            x=re.fullmatch(r"([^：:。；\n]{1,60})当前(已开启|已关闭)。",text)
            if x:
                name,state=x[1],x[2]
    label=plan.title.rsplit(" · ",1)[-1]
    aliases={"lights.fixtures.bath_panel":("人体存在平板灯","卫生间平板灯"),
             "lights.fixtures.bath_heater":("智能浴霸S1灯","浴霸灯")}
    if not name or (name!=label and aliases.get(target)!=(label,name)):
        return plan.title,[text for _,_,text in rows]
    lines=[]
    unavailable=[]
    for step,kind,text in rows:
        if step.key.target==target and kind in GOOD:
            if step.key.metric=="single_state" and text.startswith(name+"当前"):
                text="状态："+text[len(name+"当前"):]
            elif step.key.metric in {"brightness","temperature"}:
                attr="亮度" if step.key.metric=="brightness" else "色温"
                if state=="已关闭" and text==name+"当前已关闭，无法获取实时"+attr+"。" and kind=="state_limit":
                    unavailable.append(attr)
                    continue
                if text==name+"不支持"+attr+"调节。":
                    text=attr+"调节：不支持。"
                elif text.startswith(name+"当前"+attr+"："):
                    text=text[len(name+"当前"):]
        lines.append(text)
    if unavailable:
        lines.append("实时"+"、".join(unavailable)+"：灯具已关闭，无法获取。")
    return name,lines

def _all_ac(rows):
    """Group known two-device replies without discarding state qualifiers."""
    expected={"status","temp","target","count"}
    if {s.key.metric for s,_,_ in rows}!=expected or len(rows)!=4:
        return None
    rooms={"主卧空调":[],"次卧空调":[]}
    count=None
    for step,kind,text in rows:
        if step.key.target!="ac" or kind not in GOOD:
            return None
        if step.key.metric=="count":
            count=text
            continue
        parts=text.splitlines()
        if len(parts)!=2 or not all(part.startswith(name) for part,name in zip(parts,rooms)):
            return None
        for part,name in zip(parts,rooms):
            rooms[name].append(part[len(name):].lstrip("：:"))
    lines=[count]
    # Collapse repeated shutdown facts only when status, temperature
    # qualifier and target reply agree for that exact device.
    closed={}
    for name,values in rooms.items():
        if len(values)!=3 or values[0]!="已关闭。" or values[2]!="已关闭，无当前运行参数。":
            continue
        m=re.fullmatch(r"设备报告室温：(-?\d+(?:\.\d+)?)℃（空调已关闭，读数可能未实时刷新）。",values[1])
        if m:
            closed[name]=m[1]
    common=len(closed)==len(rooms)
    for name,values in rooms.items():
        if name in closed:
            lines.extend(("",name,"状态：已关闭","设备报告室温："+closed[name]+"℃"))
            if not common:
                lines.append("当前无运行参数，设备报告室温可能未实时刷新。")
        else:
            lines.extend(("",name,*values))
    if common:
        lines.extend(("","空调关闭时无当前运行参数，设备报告室温可能未实时刷新。"))
    return lines

def _filter_health(fields):
    a=re.fullmatch(r"PPC滤芯剩余(\d+(?:\.\d+)?)%，RO滤芯剩余(\d+(?:\.\d+)?)%。",fields.get("filters",""))
    b=re.fullmatch(r"设备估计PPC滤芯剩余(\d+)天，RO滤芯剩余(\d+)天。",fields.get("days",""))
    c=re.fullmatch(r"PPC滤芯([^。；\n]+)；RO滤芯([^。；\n]+)。",fields.get("replace",""))
    if not (a and b and c):
        return None
    return ["PPC滤芯：剩余"+a[1]+"%，设备估计剩余"+b[1]+"天",c[1],"",
            "RO滤芯：剩余"+a[2]+"%，设备估计剩余"+b[2]+"天",c[2]]

def _device(plan,rows):
    targets={step.key.target for step,_,_ in rows if step.key.family=="appliance"}
    name=DEVICE_NAMES.get(next(iter(targets))) if len(targets)==1 else None
    if not name or any(step.key.family!="appliance" for step,_,_ in rows):
        return plan.title,[text for _,_,text in rows]
    leaf=plan.title.rsplit(" · ",1)[-1]
    heading=name if plan.menu_scene in {"scene.appliance.airer","scene.appliance.fan"} else name+" · "+leaf
    fields={}
    for step,kind,text in rows:
        if kind in GOOD and text.startswith(name):
            fields[step.key.metric]=text[len(name):].lstrip("：:")
    if plan.menu_scene=="scene.appliance.purifier.filter_health" and len(fields)==3:
        grouped=_filter_health(fields)
        if grouped is not None:
            return heading,grouped
    same_power=(plan.menu_scene=="scene.appliance.washer.progress" and
                fields.get("status")==fields.get("power") and
                fields.get("status") in {"已关机。","已开机。"})
    airer_status=None
    if plan.menu_scene=="scene.appliance.airer":
        a=re.fullmatch(r"([^，。\n]+)，最近上报位置(\d+(?:\.\d+)?)%。",fields.get("status",""))
        b=re.fullmatch(r"最近上报位置：(\d+(?:\.\d+)?)%。",fields.get("position",""))
        if a and b and a[2]==b[1]:
            airer_status=a[1]+"。"
    lines=[]
    for step,kind,text in rows:
        metric=step.key.metric
        if kind in GOOD and text.startswith(name):
            text=text[len(name):].lstrip("：:")
            if same_power and metric=="power":
                continue
            if airer_status and metric=="status":
                text=airer_status
            if metric=="heatremain" and text.startswith("延时关闭："):
                # The source labels this as device delay-off, not explicitly
                # a heating-only timer. Do not infer a narrower function.
                text="浴霸"+text
            if metric=="status" and step.key.target=="b":
                m=re.fullmatch(r"(照明[^，。]+)，(暖风[^，。]+)，(换气[^，。]+)，(吹风[^，。]+)。",text)
                if m:
                    text="\n".join(m.groups())
        if kind=="state_limit" and text in lines:
            continue
        lines.append(text)
    return heading,lines

def _presence(rows):
    # A duration reply may already include exactly the same presence state.
    # Drop the shorter duplicate only when both replies explicitly agree.
    skip=set()
    for step,kind,text in rows:
        if step.key.metric!="presence" or kind!="ok":
            continue
        x=re.fullmatch(r"([^：。\n]+)：(未检测到人体|已检测到人体|检测到人体)。",text)
        if x and any(other.key.target==step.key.target and other.key.metric=="duration"
                and ok in {"ok","data_gap"} and re.fullmatch(re.escape(x[1]+"："+x[2])+r"(?:，设备报告已持续[^。\n]+。|，持续时间数据不可用。)",v)
                for other,ok,v in rows):
            skip.add(step)
    ordered=sorted(rows,key=lambda row:{"presence":0,"duration":1,"lux":2}.get(row[0].key.metric,3))
    return [text for step,_,text in ordered if step not in skip]

def compose_menu(plan,run,label,normalize):
    by_step={o.step:o for o in run.outcomes}
    rows=[]
    completed=True
    for step in plan.primary+plan.supplements:
        o=by_step.get(step)
        if o and o.kind=="skipped" and step in plan.supplements:
            continue
        if o is None or o.kind not in GOOD or not o.speech.strip():
            rows.append((step,"error",label(step)+"："+(o.error if o and o.error else "查询未完成。")))
            if step in plan.primary:
                completed=False
        else:
            rows.append((step,o.kind,normalize(step.key,o.speech)))
    combined=_bill_pair(plan,rows) or _latest_electric_bill(plan,rows)
    if combined is not None:
        return combined,completed
    heading=plan.title
    scene=plan.menu_scene
    if scene in {"scene.utility.summary.primary.overview","scene.utility.summary.all.overview"}:
        lines=summary_rows(rows)
        if lines is None:
            lines=[text for _,_,text in rows]
    elif scene in {"scene.utility.water.bill","scene.utility.gas.bill"}:
        bill=_latest_bill(scene,rows)
        if bill is None:
            lines=[text for _,_,text in rows]
        else:
            heading,lines=bill
    elif scene.startswith("scene.utility.gas.pay."):
        heading="华润燃气 · "+heading.rsplit(" · ",1)[-1]
        lines=_payment(rows)
    elif scene=="scene.utility.gas.tier.details":
        heading="华润燃气 · 阶梯详情"
        lines=_tier(rows)
    elif scene.startswith("scene.lights.fixtures."):
        heading,lines=_fixture(plan,rows)
    elif scene.startswith("scene.lights."):
        lines=_scoped_lights(rows)
        if scene=="scene.lights.all":
            lines=_light_list_lines(lines)
    elif scene=="scene.appliance.ac.all":
        lines=_all_ac(rows)
        if lines is None:
            lines=[text for _,_,text in rows]
    elif scene.startswith("scene.appliance."):
        heading,lines=_device(plan,rows)
    elif scene=="scene.home.presence.whole":
        lines=presence_overview(rows)
        if lines is None:
            lines=[text for _,_,text in rows]
    elif scene.startswith("scene.home.presence."):
        lines=_presence(rows)
    elif scene=="scene.home.env.whole":
        lines=environment_overview(rows)
        if lines is None:
            lines=[text for _,_,text in rows]
    else:
        lines=[text for _,_,text in rows]
    if scene=="scene.home.overview":
        # The overview provider reports actual operation, not all powered-on
        # devices. Keep the separate registered apps_on outcome (including
        # idle devices, unknowns and the heater's combustion caveat).
        # Insert only into a known section boundary; otherwise retain every
        # outcome verbatim. Do not infer running from powered-on status.
        first=next((text for step,kind,text in rows if
                    step.key.metric=="overview" and kind!="error"),None)
        extra=[text for step,kind,text in rows if step.key.metric=="apps_on"]
        if first is not None and first.startswith("全屋概况\n\n👨‍👩‍👧‍👦 家庭成员（Wi-Fi）\n"):
            # RC.3 overview includes all relevant active states from one snapshot.
            # Retain the registered secondary outcome for execution evidence,
            # but do not reinsert idle/powered-on devices. Never hide a failure.
            failures=[text for step,kind,text in rows if step.key.metric=="apps_on" and kind=="error"]
            return first+("\n\n"+"\n".join(failures) if failures else ""),completed
        if first is not None and extra:
            marker="\n\n室内环境\n"
            if first.startswith("全屋概况\n\n") and "\n\n家电\n" in first and first.count(marker)==1:
                return first.replace(marker,"\n"+"\n".join(extra)+marker,1),completed
            return (first if first.startswith("全屋概况\n") else
                    render_section("全屋概况",[first]))+"\n\n"+"\n".join(extra),completed
    if scene=="scene.home.access.curtains":
        # Preserve aggregate intent even when only one curtain is readable.
        return render_section(heading,lines),completed
    # Single existing aggregate replies already contain their own heading.
    # Multi-field scenes get a readable title and stable result order.
    if len(rows)==1 and not plan.supplements and rows[0][1]!="error" and not scene.startswith("scene.lights.fixtures."):
        return rows[0][2],completed
    return render_section(heading,lines),completed
