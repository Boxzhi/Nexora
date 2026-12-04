"""Standalone registered recognition over the bundled, sanitized legacy grammar.

A match is a capability ID plus validated parameters, not an executable
intent or entity ID. Runtime binding, visibility, user permissions, control
boundary and context checks remain the Agent's responsibility. This stage
does not wire this index into the production Agent.
"""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
import hashlib
import json
from .recognition import Rule, SentenceIndex, Candidate, compile_template, literal
from .menu import PARAMETERS, parse_parameter, FutureDateError
from .semantic_lexicon import UTILITY_NOUNS, utility_noun_phrases

ROOT=Path(__file__).parent
CORPUS_SHA256="60273bcc643a196c16cabe189546fb6716efea89eea5c7dcb0da37ee22e0cc12"
COUNTS={"LuxeLightQuery":33,"LuxeApplianceQuery":799,"LuxeUtilityQuery":386,"LuxeHomeQuery":478}
CATALOGS={"lights":144,"appliance":78,"utility":136,"home":85}
FIXTURE_ALIASES={
 "living_ceiling":("客厅吸顶灯","客厅主灯","客厅大灯","客厅灯"),
 "living_spot":("客厅射灯",),
 "living_strip":("客厅灯带",),
 "dining_fan":("餐厅风扇灯","餐厅主灯","米家风扇灯","餐厅灯","风扇灯"),
 "dining_strip":("餐边柜灯带","餐厅灯带","餐边柜灯"),
 "master_ceiling":("主卧吸顶灯","主卧灯","主卧主灯"),
 "secondary_ceiling":("次卧吸顶灯","次卧灯","次卧主灯"),
 "child_ceiling":("儿童房吸顶灯","儿童房灯","儿童房主灯"),
 "entry_downlight":("玄关筒灯","玄关灯","进门灯"),
 "shoe_strip":("鞋柜灯带","鞋柜灯","玄关灯带"),
 "hall_downlight":("过道筒灯","过道灯","走廊灯"),
 "kitchen_downlight":("厨房筒灯","厨房灯"),
 "bath_panel":("人体存在平板灯","卫生间主灯","卫生间平板灯","卫生间灯"),
 "bath_heater":("智能浴霸S1灯","浴霸灯","浴霸照明"),
 "airer":("晾衣架灯","阳台灯","晾衣机灯"),
}
SCOPE_ALIASES=(("客厅","ke_ting"),("餐厅","can_ting"),("主卧","zhu_wo"),
 ("次卧","ci_wo"),("儿童房","er_tong_fang"),("玄关","xuan_guan"),
 ("过道","guo_dao"),("厨房","chu_fang"),("卫生间","wei_sheng_jian"),
 ("阳台","yang_tai"),("走廊","guo_dao"),("全屋","all"),("家里","all"),("家中","all"))
EXTRA_BATTERY=("家里有哪些低电量设备","家里哪些设备电量不足",
 "有哪些低电量设备","低电量设备","哪些设备电量不足")
CN="零一二三四五六七八九"

def chinese_small(n):
    if n<10:
        return CN[n]
    return (CN[n//10] if n>=20 else "")+"十"+(CN[n%10] if n%10 else "")

def load_rules():
    raw=(ROOT/"grammar"/"sentences.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=CORPUS_SHA256:
        raise ValueError("Bundled grammar integrity mismatch")
    data=json.loads(raw)
    if len(data)!=1696 or Counter(x[0] for x in data)!=COUNTS:
        raise ValueError("Bundled grammar count mismatch")
    rules=tuple(Rule(intent,tuple(sorted(slots.items())),template) for intent,slots,template in data)
    return rules

def _aliases(extra,allowed):
    rows=[]
    for i,pair in enumerate(extra):
        if i>=512 or type(pair) not in (tuple,list) or len(pair)!=2:
            raise ValueError("Invalid local alias")
        label,target=pair
        if type(label) is not str or type(target) is not str or target not in allowed:
            raise ValueError("Unknown alias target")
        rows.append((label,target))
    return tuple(rows)

def lists_for(*,fixture_aliases=(),scope_aliases=(),account_aliases=()):
    """Local aliases name only already-defined semantic roles, not entities."""
    fixtures=tuple((alias,"lights.fixtures."+role) for role,aliases in FIXTURE_ALIASES.items() for alias in aliases)
    scopes=SCOPE_ALIASES
    accounts=(("家里","j"),("家中","j"),("主住所","j"),("主账户","j"),("第二账户","l"),("次住所","l"))
    return {
        "luxe_light_id":fixtures+_aliases(fixture_aliases,{v for _,v in fixtures}),
        "luxe_light_scope":scopes+_aliases(scope_aliases,{v for _,v in scopes}),
        "luxe_utility_property":accounts+_aliases(account_aliases,{"j","l"}),
        "luxe_utility_month":tuple((s,n) for n in range(1,13) for s in (str(n)+"月",chinese_small(n)+"月")),
        "luxe_utility_year":tuple((s,n) for n in range(2000,2100) for s in (str(n),"".join(CN[int(c)] for c in str(n)))),
        "luxe_utility_day":tuple((s,n) for n in range(1,32) for s in (str(n),chinese_small(n))),
    }

def _key(intent,slots,parameters):
    return intent,tuple(sorted(slots.items())),tuple(sorted(parameters))

@dataclass(frozen=True,slots=True)
class RegisteredMatch:
    status:str
    capability:str|None=None
    params:tuple=()
    date_error:str=""

@dataclass(frozen=True,slots=True)
class Contract:
    cid:str
    parameter:str|None
    parameter_slots:tuple
    year_offset:int

class CapabilityIndex:
    """Only immutable signatures from the bundled catalog are authoritative."""
    def __init__(self):
        rows={}
        ids=set()
        all_parameters=set()
        for module,count in CATALOGS.items():
            caps=json.loads((ROOT/"catalogs"/(module+".json")).read_text(encoding="utf-8"))["capabilities"]
            if len(caps)!=count:
                raise ValueError("Invalid built-in capability count")
            for cap in caps:
                cid,intent=cap["id"],cap["intent"]
                fixed=dict(cap["slots"])
                p=cap.get("parameter")
                parameters=cap.get("parameter_slots",{})
                native=cap.get("native_slots",{})
                offset=cap.get("parameter_year_offset",0)
                if (cid in ids or cap.get("read_only") is not True or intent not in COUNTS
                    or set(parameters)!=set(PARAMETERS.get(p,())) or (p is not None and p not in PARAMETERS)
                    or offset not in (0,-1) or len(set(parameters.values()))!=len(parameters)
                    or set(fixed)&set(parameters.values()) or any(type(v) is not str for v in fixed.values())):
                    raise ValueError("Invalid registered recognition contract")
                if native:
                    if native!={"luxe_light_id":"light"} or intent!="LuxeLightQuery" or p or not cap["category"].startswith("lights.fixtures."):
                        raise ValueError("Invalid fixture recognition contract")
                    fixed["luxe_light_id"]=cap["category"]
                key=_key(intent,fixed,parameters.values())
                if key in rows:
                    raise ValueError("Ambiguous registered signature")
                rows[key]=Contract(cid,p,tuple(sorted(parameters.items())),offset)
                ids.add(cid)
                all_parameters.update(parameters.values())
        if len(ids)!=443:
            raise ValueError("Invalid registered count")
        self._rows=MappingProxyType(rows)
        self.ids=frozenset(ids)
        self._parameters=frozenset(all_parameters)

    def resolve(self,candidate,today):
        if not isinstance(candidate,Candidate) or type(candidate.slots) is not tuple:
            return RegisteredMatch("invalid")
        slots=dict(candidate.slots)
        if len(slots)!=len(candidate.slots):
            return RegisteredMatch("invalid")
        params={k:v for k,v in slots.items() if k in self._parameters}
        fixed={k:v for k,v in slots.items() if k not in self._parameters}
        try:
            contract=self._rows.get(_key(candidate.intent,fixed,params))
        except (TypeError,ValueError):
            return RegisteredMatch("invalid")
        if contract is None:
            return RegisteredMatch("unregistered")
        if any(type(v) is not int for v in params.values()):
            return RegisteredMatch("invalid_date",date_error="invalid")
        if not contract.parameter:
            return RegisteredMatch("matched",contract.cid)
        mapping=dict(contract.parameter_slots)
        try:
            values=[str(params[mapping[k]]) for k in PARAMETERS[contract.parameter]]
            checked=parse_parameter(contract.parameter,"-".join(values),today,
                base_year=today.year+contract.year_offset)
        except FutureDateError:
            return RegisteredMatch("invalid_date",date_error="future")
        except (ValueError,KeyError,TypeError,OverflowError):
            return RegisteredMatch("invalid_date",date_error="invalid")
        return RegisteredMatch("matched",contract.cid,tuple(sorted(checked.items())))

def terse_bill_rules(rules):
    """Derive reviewed short forms from existing absolute bill contracts.

    Use the same account slot (including runtime aliases), never infer an
    entity or a new period. Water's explicit monthly year is resolved by
    the structured planner against the existing relative-year contracts.
    """
    extra=[]
    for rule in rules:
        if rule.intent!="LuxeUtilityQuery":
            continue
        slots=dict(rule.slots)
        if slots.get("utility_period")!="explicit":
            continue
        metric=slots.get("utility_metric")
        template=rule.template
        if metric=="h_month_cost" and template.endswith(("电费是多少","燃气费是多少")):
            extra.append(Rule(rule.intent,rule.slots,template.removesuffix("是多少")))
        elif metric=="h_year_cost" and "年账单累计" in template:
            extra.append(Rule(rule.intent,rule.slots,template.replace("年账单累计","年",1)))
    return tuple(extra)

def utility_noun_rules():
    """Add exact aliases without rewriting the integrity-pinned source corpus."""
    extra=[]
    for kind,metric,period in UTILITY_NOUNS:
        slots={"utility_kind":kind,"utility_metric":metric}
        if period:
            slots["utility_period"]=period
        scoped=tuple(sorted(slots.items()))
        default=tuple(sorted({**slots,"luxe_utility_property":"j"}.items()))
        for phrase in utility_noun_phrases(kind,metric,period):
            extra.append(Rule("LuxeUtilityQuery",default,phrase))
            extra.append(Rule("LuxeUtilityQuery",scoped,"{luxe_utility_property}[的]"+phrase))
    return tuple(extra)

def curtain_name_rules(rules,aliases):
    """Extend only existing curtain query signatures; no new capability."""
    extra=[]
    targets={"主卧","次卧","客餐厅"}
    for name,target in _aliases(aliases,targets):
        try:
            literal(name)
        except ValueError:
            continue
        if len(name)>48 or any(c in name for c in "：:；;。！？?!，,、"):
            continue
        prefix=target+"窗帘"
        if name==prefix:
            continue
        for rule in rules:
            slots=dict(rule.slots)
            if (rule.intent=="LuxeHomeQuery" and slots.get("luxe_home_target")==target
                    and slots.get("luxe_home_query") in {"curtain","curtain_pos"}
                    and rule.template.startswith(prefix)):
                extra.append(Rule(rule.intent,rule.slots,name+rule.template[len(prefix):]))
    return tuple(extra)

class RegisteredRecognizer:
    def __init__(self,*,curtain_aliases=(),**local_aliases):
        base=load_rules()
        self.rules=base+curtain_name_rules(base,curtain_aliases)+terse_bill_rules(base)+utility_noun_rules()+tuple(Rule("LuxeHomeQuery",(("luxe_home_query","battery_low"),("luxe_home_target","all")),s) for s in EXTRA_BATTERY)
        self.index=SentenceIndex(self.rules,lists_for(**local_aliases))
        self.catalog=CapabilityIndex()

    def recognize(self,text,today):
        raw=self.index.recognize(text)
        if raw.status!="matched":
            # Never drop an unregistered or invisible candidate to make an
            # ambiguous utterance appear uniquely executable.
            return RegisteredMatch(raw.status)
        return self.catalog.resolve(raw.candidates[0],today)
