"""Presentation only: semantic group labels, never executable identity."""
from .discovery.provider_roles import GROUPS
from .core.bindings import BindingDisposition

CATEGORIES=("utility","lights","appliance","home")
FIXTURES=dict(zip(("living_ceiling","living_spot","living_strip","dining_fan","dining_strip",
    "master_ceiling","secondary_ceiling","child_ceiling","entry_downlight","shoe_strip",
    "hall_downlight","kitchen_downlight","bath_panel","bath_heater","airer"),
    ("Living room ceiling light","Living room spotlights","Living room light strip",
     "Dining room fan light","Dining room cabinet light strip","Primary bedroom ceiling light",
     "Second bedroom ceiling light","Children's room ceiling light","Entry downlight",
     "Shoe cabinet light strip","Hallway downlight","Kitchen downlight","Bathroom panel light",
     "Bath heater light","Drying rack light")))
APPLIANCES={"w":"Washing machine","m":"Primary bedroom AC","s":"Second bedroom AC",
    "b":"Bath heater","a":"Drying rack","f":"Dining room fan","p":"Water purifier"}
ROOMS={"主卧":"Primary bedroom","次卧":"Second bedroom","客餐厅":"Living and dining room",
       "玄关":"Entry","客厅":"Living room","阳台":"Balcony","厨房":"Kitchen","卫生间":"Bathroom"}
FAMILY={"爸爸":"Father","妈妈":"Mother","爷爷":"Grandfather","奶奶":"Grandmother"}
BATTERIES=dict(zip(("玄关人体传感器","客厅人体传感器","阳台人体传感器","厨房人体传感器",
    "厨房水浸卫士","阳台水浸传感器","马桶盖传感器","主卧温湿度计","次卧温湿度计",
    "客餐厅温湿度计","门锁主电池","门锁猫眼电池"),
    ("Entry presence sensor","Living room presence sensor","Balcony presence sensor",
    "Kitchen presence sensor","Kitchen leak sensor","Balcony leak sensor","Toilet lid sensor",
    "Primary bedroom climate sensor","Second bedroom climate sensor","Living/dining climate sensor",
    "Door lock main battery","Door lock camera battery")))
SIMPLE={"utility.e.j":"Primary electricity account","utility.e.l":"Second electricity account",
    "utility.g":"Gas account","utility.w":"Water account","home.lock":"Entry door lock",
    "home.lid":"Toilet lid","home.heater":"Gas water heater","home.protector":"Main circuit protector",
    "home.gasdebt":"Gas debt","home.utility":"Utility safety accounts"}
ACTIONS={"edit":("手动绑定","Manual binding"),"candidate":("确认候选","Confirm candidate"),
         "exclude":("排除","Exclude"),"restore":("清除绑定决定","Clear binding decision")}
STATUS={"saved":("已绑定","Bound"),"excluded":("已排除","Excluded"),
        "candidate":("待确认","Candidate"),"ambiguous":("存在歧义","Ambiguous"),
        "unconfigured":("未配置","Not configured")}
ORIGINS={"metadata":("设备信息","Device metadata"),"adapter":("厂商适配","Vendor adapter"),
         "legacy":("旧映射","Legacy mapping"),"manual":("手动","Manual"),"confirmed":("已确认","Confirmed")}
ROLE_ZH={"light":"照明","power":"电源","cycle":"运行周期","phase":"运行阶段","mode":"模式","program":"程序","door":"门状态","lock":"锁状态","child":"童锁","hh":"剩余小时","mm":"剩余分钟","message":"提示","temp":"温度","spin":"转速","rinse":"漂洗","detergent":"洗涤剂","softener":"柔顺剂","water":"用水量","energy":"用电量","totalwater":"累计用水","totalenergy":"累计用电","cycles":"累计次数","main":"主实体","heat":"暖风","blow":"吹风","vent":"换气","heatlevel":"暖风档位","ventlevel":"换气档位","blowlevel":"吹风档位","fault":"故障","sterilize":"杀菌状态","steriletime":"杀菌时间","lighttimer":"照明定时","lightremain":"照明剩余时间","heattimer":"暖风定时","heatremain":"暖风剩余时间","target":"目标温度","final":"最终位置事件","moving":"移动位置事件","speed":"速度","upper":"上限","lower":"下限","natural":"自然风","ppc":"PPC滤芯寿命","ro":"RO滤芯寿命","ppcd":"PPC剩余天数","rod":"RO剩余天数","bits":"故障位","tds":"TDS","volume":"水量","duration":"时长","holiday":"假日模式","balance":"余额","daily":"日用量","latest_usage":"最新账单用量","latest_cost":"最新账单费用","year_usage":"年度用量","year_cost":"年度费用","history":"历史缓存","debt":"欠费","prior_usage":"上期用量","read":"抄表日期","meter":"表读数","last_pay":"最近缴费金额","last_pay_date":"最近缴费日期","last_pay_channel":"最近缴费渠道","year_pay":"年度缴费","year_pay_count":"年度缴费次数","settlement":"结算状态","tier1_price":"第1阶梯单价","tier1_used":"第1阶梯已用量","tier1_remaining":"第1阶梯剩余量","tier1_limit":"第1阶梯阶梯上限","tier2_price":"第2阶梯单价","tier2_used":"第2阶梯已用量","tier2_remaining":"第2阶梯剩余量","tier2_limit":"第2阶梯阶梯上限","tier3_price":"第3阶梯单价","tier3_used":"第3阶梯已用量","fresh":"账单数据新鲜度","status":"状态","payfresh":"缴费数据新鲜度","bill_month":"账单月份","prior_read":"上期抄表日期","update":"更新时间","payment_update":"缴费更新时间","bill":"账单","tracker":"Wi-Fi追踪实体","hum":"湿度","presence":"人体感应","lux":"光照度","present":"有人持续时间","absent":"无人持续时间","battery":"电量","moisture":"水浸","cover":"窗帘","event":"门锁事件","lid_event":"马桶盖开合事件","contact":"接触传感器","e1":"电费账户一","e2":"电费账户二","g":"燃气账户","w":"水务账户"}
ROLE_EN={"light":"light","power":"power","cycle":"cycle","phase":"phase","mode":"mode","program":"program","door":"door","lock":"lock","child":"child","hh":"hh","mm":"mm","message":"message","temp":"temp","spin":"spin","rinse":"rinse","detergent":"detergent","softener":"softener","water":"water","energy":"energy","totalwater":"totalwater","totalenergy":"totalenergy","cycles":"cycles","main":"main","heat":"heat","blow":"blow","vent":"vent","heatlevel":"heatlevel","ventlevel":"ventlevel","blowlevel":"blowlevel","fault":"fault","sterilize":"sterilize","steriletime":"steriletime","lighttimer":"lighttimer","lightremain":"lightremain","heattimer":"heattimer","heatremain":"heatremain","target":"target","final":"final","moving":"moving","speed":"speed","upper":"upper","lower":"lower","natural":"natural","ppc":"ppc","ro":"ro","ppcd":"ppcd","rod":"rod","bits":"bits","tds":"tds","volume":"volume","duration":"duration","holiday":"holiday","balance":"balance","daily":"daily","latest_usage":"latest usage","latest_cost":"latest cost","year_usage":"year usage","year_cost":"year cost","history":"history","debt":"debt","prior_usage":"prior usage","read":"read","meter":"meter","last_pay":"last pay","last_pay_date":"last pay date","last_pay_channel":"last pay channel","year_pay":"year pay","year_pay_count":"year pay count","settlement":"settlement","tier1_price":"tier1 price","tier1_used":"tier1 used","tier1_remaining":"tier1 remaining","tier1_limit":"tier1 limit","tier2_price":"tier2 price","tier2_used":"tier2 used","tier2_remaining":"tier2 remaining","tier2_limit":"tier2 limit","tier3_price":"tier3 price","tier3_used":"tier3 used","fresh":"fresh","status":"status","payfresh":"payfresh","bill_month":"bill month","prior_read":"prior read","update":"update","payment_update":"payment update","bill":"bill","tracker":"tracker","hum":"hum","presence":"presence","lux":"lux","present":"present","absent":"absent","battery":"battery","moisture":"moisture","cover":"cover","event":"event","lid_event":"toilet lid open/close event","contact":"contact","e1":"e1","e2":"e2","g":"g","w":"w"}

def chinese(hass):
    return getattr(getattr(hass,"config",None),"language","").lower().startswith("zh")

def localized(pair,zh):
    return pair[0 if zh else 1]

def group_name(cid,zh):
    spec=GROUPS[cid]
    if cid.startswith("home."):
        parts=cid.split(".")
        if len(parts)==3:
            _,kind,key=parts
            prefixes={"family":("家庭成员","Family"),"environment":("环境温湿度","Room climate"),
                      "presence":("感应","Presence"),"battery":("电量","Battery"),
                      "water":("水浸","Leak sensor"),"curtain":("窗帘","Curtain"),
                      "light":("照明状态","Lighting"),"appliance":("家电状态","Appliance")}
            if zh:
                return prefixes[kind][0]+" · "+spec.name
            name=({"family":FAMILY,"environment":ROOMS,"presence":ROOMS,"battery":BATTERIES,
                   "water":ROOMS,"curtain":ROOMS,"light":FIXTURES,"appliance":APPLIANCES}[kind][key])
            return prefixes[kind][1]+" · "+name
    if zh:
        return spec.name
    if cid.startswith("lights."):
        return FIXTURES[cid.split(".")[-1]]
    if cid.startswith("appliance."):
        return APPLIANCES[cid.split(".")[-1]]
    return SIMPLE[cid]

def group_choices(view,category,zh):
    from .discovery.provider_editor import discovery_candidates
    from .discovery.resolver import IdentityResolver,ResolutionStatus
    candidates=discovery_candidates(view.preview)
    resolver=IdentityResolver(view.inventory)
    choices={}
    for cid,spec in GROUPS.items():
        if cid.split(".",1)[0]!=category:
            continue
        saved=view.snapshot.get(spec.target)
        if getattr(view,"dynamic_openings",False):
            from .discovery.openings import legacy_opening_group
            if legacy_opening_group(cid) and saved is None:
                continue
        count=sum(b.target==spec.target for b in candidates)
        status=("excluded" if saved.disposition==BindingDisposition.EXCLUDED else "saved") if saved else (
            "ambiguous" if count>1 else "candidate" if count else "unconfigured")
        label=group_name(cid,zh)
        if saved and saved.name!=spec.name and saved.name!=label:
            label+=" · "+saved.name
        # Keep saved binding status distinct from current reference health.
        # Registry rename is resolved by stable identity, not an ID string.
        if status=="saved" and saved.disposition==BindingDisposition.ACTIVE:
            states={resolver.resolve(e).status for r in saved.roles for e in r.entities}
            if states & {ResolutionStatus.MISSING,ResolutionStatus.DISABLED}:
                label+=" · "+("实体待修复" if zh else "References need review")
            elif ResolutionStatus.TEMPORARY in states:
                label+=" · "+("实体暂不可用" if zh else "Entities temporarily unavailable")
        choices[cid]=label+"（"+localized(STATUS[status],zh)+"）" if zh else label+" ("+localized(STATUS[status],zh)+")"
    return choices

def mapping_lines(binding,inventory,zh):
    names={e.ref.identity:e.name for e in inventory.entities}
    labels=ROLE_ZH if zh else ROLE_EN
    return tuple(labels.get(r.role,r.role)+": "+", ".join(
        (names[e.identity]+" ("+e.entity_id+")") if names.get(e.identity) and names[e.identity]!=e.entity_id
        else e.entity_id for e in r.entities) for r in binding.roles)
