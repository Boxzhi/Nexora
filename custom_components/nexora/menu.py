"""Validated declarative registry and isolated in-memory menu sessions."""
from dataclasses import dataclass, replace
from contextvars import ContextVar
from datetime import date
import re
from string import Formatter
from time import monotonic
from .capability import validate_requirements
from .followup import Followups
from .context_transitions import Selection

HELP = {"help", "帮助", "使用指南", "你能做什么"}
EXIT = {"exit", "退出", "关闭菜单"}
BACK = {"0", "back", "返回", "上一级"}
PAGE_SIZE = 20
NEXT = {"99", "next", "下一页"}
PREV = {"98", "prev", "上一页"}
# Canonical decimal selection; no leading zeros and no paging commands in paths.
CHOICE = r"(?:[1-9]|1[0-9]|20)"
CHOICE_RE = re.compile(CHOICE)
PATH_RE = re.compile(rf"{CHOICE}(?:\.{CHOICE})*")
RESERVED = HELP | EXIT | BACK | NEXT | PREV
FOOTER = "回复数字选择，help 返回主菜单，exit 退出菜单。"
PARAMETERS = {
    "month": ("month",),
    "year": ("year",),
    "year_month": ("year", "month"),
    "date": ("year", "month", "day"),
    "month_day": ("month", "day"),
}
PROMPTS = {"month": "月份（1–12）", "year": "年份（2000–2099）", "year_month": "年月（YYYY-MM）", "date": "日期（YYYY-MM-DD）", "month_day": "月日（MM-DD）"}
ID = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*\Z")
SLOT = re.compile(r"[a-zA-Z][a-zA-Z0-9_]*\Z")
TRANSLATE = str.maketrans("０１２３４５６７８９－．", "0123456789-.")

@dataclass(frozen=True)
class Item:
    id: str
    name: str
    parent: str
    order: int
    kind: str
    aliases: tuple = ()
    icon: str = ""

@dataclass
class Session:
    node: str
    page: int
    expires: float
    shown: tuple
    pending: str | None = None
    view: str = "detail"
    opening_key: tuple | None = None

@dataclass(frozen=True)
class Reply:
    text: str = ""
    capability: str | None = None
    sentence: str = ""
    slots: dict | None = None
    scene: str | None = None
    params: tuple = ()
    opening: tuple | None = None

@dataclass(frozen=True)
class OpeningMenu:
    key: tuple
    items: dict
    requests: dict
    hidden: frozenset = frozenset()

OPENING_PARENT="scene.home.access"
OPENING_DEVICES=OPENING_PARENT+".dynamic_devices"

def opening_device_labels(rows):
    """Share the exact menu labels with scoped language matching."""
    ordered=sorted(rows.items(),key=lambda item:(item[1]["kind"],item[1]["name"],item[0]))
    counts={}
    for _,row in ordered:
        counts[row["name"]]=counts.get(row["name"],0)+1
    for target,row in ordered:
        name=row["name"]
        if counts[name]>1:
            # Distinguish equal labels without making the display name an
            # executable identifier. The exact target remains opaque.
            name+=" · "+str(row.get("cover") or row.get("contact") or target[-12:])
        yield target,name[:150]


def opening_menu(profile):
    """Request-local overlay, never added to the fixed capability registry."""
    rows=profile.home.data.get("openings",{})
    if not rows and not profile.home.data.get("dynamic_openings"):
        return None
    items={}
    requests={}
    def leaf(id,name,order,query,target="all",parent=OPENING_PARENT):
        items[id]=Item(id,name,parent,order,"opening_query")
        requests[id]=(query,target)
    items[OPENING_PARENT]=Item(OPENING_PARENT,"门锁及开合设备","scene.home",50,"menu")
    if any(row["kind"]=="curtain" for row in rows.values()):
        leaf(OPENING_PARENT+".curtains","全屋窗帘",20,"curtains")
    if any(row["purpose"]=="window" for row in rows.values()):
        leaf(OPENING_PARENT+".windows","窗户状态",30,"windows")
    if any(row["purpose"] in ("door","garage") for row in rows.values()):
        leaf(OPENING_PARENT+".dynamic_doors","房门状态",40,"opening_doors")
    if any(row["kind"]=="contact" and row["purpose"] not in ("window","door","garage") for row in rows.values()):
        leaf(OPENING_PARENT+".dynamic_other","其他开合设备",50,"opening_other")
    if rows:
        items[OPENING_DEVICES]=Item(OPENING_DEVICES,"单个设备查询",OPENING_PARENT,60,"menu")
    for i,(target,name) in enumerate(opening_device_labels(rows)):
        leaf(OPENING_DEVICES+"."+target.rsplit(":",1)[-1],name,i,
             "opening_state",target,parent=OPENING_DEVICES)
    key=(profile.revision,tuple((i,item.name,requests.get(i)) for i,item in items.items()))
    hidden=frozenset(('scene.home.devices.lid',)) if any(row.get('legacy_target')=='home.lid' for row in rows.values()) else frozenset()
    return OpeningMenu(key,items,requests,hidden)

_OPENING_STATE_TAILS=frozenset(("", "状态","开合状态","开了吗","关了吗","打开了吗","关闭了吗",
    "合上了吗","开着吗","关着吗","是否打开","是否关闭","有没有打开","有没有关闭","打开没","关闭没",
    "开了没","关了没","现在状态","现在开着吗","现在关着吗","状态如何","状态怎么样","关好了吗"))
_OPENING_POSITION_TAILS=frozenset(("开合百分比","开合百分比是多少","百分比","百分比是多少","开合位置",
    "开合位置是多少","打开了多少","开了多少","打开多少","开合程度","开合程度是多少","开到多少"))
_OPENING_PURPOSE_LABEL={"window":"窗户","door":"房门","lid":"马桶盖","cabinet":"柜门",
                        "drawer":"抽屉","garage":"车库门"}
_OPENING_AGGREGATES={
    "curtains":("全屋窗帘","全屋窗帘状态","所有窗帘状态","家里窗帘状态","家里窗帘关了吗","窗帘状态"),
    "windows":("全屋窗户","全屋窗户状态","窗户状态","家里窗户关了吗","家里窗户状态","所有窗户状态","窗户关了吗"),
    "opening_doors":("房门状态","全屋房门状态","所有房门状态","房门关了吗"),
    "opening_other":("其他开合设备","其他开合设备状态"),
    "opening_all":("全屋开合设备","全屋开合设备状态","开合设备状态","所有开合设备状态"),
    "windows_open":("哪些窗户没关","哪些窗户开着","哪些窗户打开了","有没有窗户没关","哪些窗户处于打开状态"),
    "opening_open":("哪些开合设备处于打开状态","哪些开合设备打开了","哪些开合设备没关"),
}
def opening_surface(text):
    from .natural_language import surface
    return re.sub(r"\s+","",surface(text))

def opening_aliases(data):
    result={}
    for target,row in data.get("openings",{}).items():
        names={row["name"]}
        area=row.get("area_name")
        noun="窗帘" if row["kind"]=="curtain" else _OPENING_PURPOSE_LABEL.get(row["purpose"],row.get("custom_purpose"))
        if area and noun:
            names.update((area+noun,area+"的"+noun))
        if area:
            names.add(area+row["name"])
        for name in names:
            alias=opening_surface(name)
            if alias and not alias.isdecimal() and alias not in RESERVED:
                result.setdefault(alias,set()).add(target)
    return result

def opening_allowed(data,query,target):
    rows=data.get("openings",{})
    if query in ("opening_state","opening_position"):
        return target in rows and (query!="opening_position" or rows[target]["kind"]=="curtain")
    if target!="all" or not rows:
        return False
    if query=="curtains":
        return any(row["kind"]=="curtain" for row in rows.values())
    if query in ("windows","windows_open"):
        return any(row["purpose"]=="window" for row in rows.values())
    if query=="opening_doors":
        return any(row["purpose"] in ("door","garage") for row in rows.values())
    if query=="opening_other":
        return any(row["kind"]=="contact" and row["purpose"] not in ("window","door","garage") for row in rows.values())
    return query in ("opening_all","opening_open")

def opening_language(data,text,prior=None):
    """Finite full-match grammar; never discard unrecognized suffixes."""
    from .natural_language import WRAPPERS
    rows=data.get("openings",{})
    if not rows:
        return None
    value=opening_surface(text)
    for wrapper in WRAPPERS:
        if value.startswith(wrapper):
            value=value[len(wrapper):]
            break
    for prefix in ("当前","现在","目前","此刻"):
        if value.startswith(prefix):
            value=value[len(prefix):]
            break
    # Match the displayed hierarchy exactly, including disambiguated names.
    # Do not strip arbitrary prefixes, control fragments or entity IDs.
    scoped="全屋状态·门锁及开合设备·"
    if value.startswith(scoped):
        tail=value[len(scoped):]
        groups={"全屋窗帘":"curtains","窗户状态":"windows",
                "房门状态":"opening_doors","其他开合设备":"opening_other"}
        if tail in groups:
            q=groups[tail]
            return Reply(opening=(q,"all")) if opening_allowed(data,q,"all") else None
        device="单个设备查询·"
        if tail.startswith(device):
            targets=[t for t,name in opening_device_labels(rows)
                     if opening_surface(name)==tail[len(device):]]
            if len(targets)>1:
                return Reply("存在多个匹配的开合设备，请明确房间及设备名称，或通过菜单选择。")
            if len(targets)==1 and opening_allowed(data,"opening_state",targets[0]):
                return Reply(opening=("opening_state",targets[0]))
        return None
    for q,phrases in _OPENING_AGGREGATES.items():
        if value in phrases:
            return Reply(opening=(q,"all")) if opening_allowed(data,q,"all") else None
    aliases=opening_aliases(data)
    matches=set()
    for alias,targets in aliases.items():
        if value.startswith(alias):
            tail=value[len(alias):].removeprefix("的")
            if tail in _OPENING_STATE_TAILS:
                matches.update(("opening_state",t) for t in targets)
            elif tail in _OPENING_POSITION_TAILS:
                matches.update(("opening_position",t) for t in targets if rows[t]["kind"]=="curtain")
    if prior is not None and not matches:
        metric,target=prior
        previous=rows.get(target)
        if previous is not None:
            if value in ("百分比呢","开合百分比呢","开了多少","打开了多少","位置呢","开合位置呢"):
                if previous["kind"]=="curtain":
                    matches.add(("opening_position",target))
            elif value in ("状态呢","开合状态呢"):
                matches.add(("opening_state",target))
            elif value.endswith("呢"):
                subject=value[:-1]
                for prefix in ("那么","那"):
                    if subject.startswith(prefix):
                        subject=subject[len(prefix):]
                        break
                if subject:
                    for t,row in rows.items():
                        if (row["kind"],row["purpose"])!=(previous["kind"],previous["purpose"]):
                            continue
                        area=opening_surface(row.get("area_name") or "")
                        noun="窗帘" if row["kind"]=="curtain" else _OPENING_PURPOSE_LABEL.get(row["purpose"],row.get("custom_purpose"))
                        if t in aliases.get(subject,()) or subject==area or (
                                noun and opening_surface(row["name"])==subject+opening_surface(noun)):
                            matches.add((metric,t))
    if len(matches)>1:
        return Reply("存在多个匹配的开合设备，请明确房间及设备名称，或通过菜单选择。")
    if matches:
        q,t=next(iter(matches))
        if opening_allowed(data,q,t):
            return Reply(opening=(q,t))
    return None

def opening_control(data,text):
    value=opening_surface(text)
    for name in opening_aliases(data):
        for action in ("开","关","关上","合上","拉开","拉上","打开","关闭","开启","关掉"):
            if value in (action+name,name+action,"把"+name+action,"将"+name+action,
                         "帮我"+action+name,"请"+action+name):
                return True
    return False

class FutureDateError(ValueError):
    """A valid calendar date outside the current query horizon."""


def parse_parameter(kind, text, today, base_year=None):
    """Parse only an explicitly requested parameter; reject invalid/future dates."""
    if not re.fullmatch(r"[0-9]{1,4}(?:-[0-9]{1,2}){0,2}", text):
        raise ValueError("Invalid number")
    fields = PARAMETERS[kind]
    values = tuple(map(int, text.split("-")))
    if len(values) != len(fields):
        raise ValueError("Wrong number of fields")
    p = dict(zip(fields, values))
    y, m, d = p.get("year", base_year if base_year is not None else today.year), p.get("month", 1), p.get("day", 1)
    if not 2000 <= y <= 2099:
        raise ValueError("Invalid or future date")
    if date(y, m, d) > today:
        raise FutureDateError("Invalid or future date")
    return p

class Menu:
    def __init__(self, catalogs, settings=None, clock=monotonic, ttl=600, max_sessions=256):
        self.clock, self.ttl, self.max_sessions = clock, ttl, max_sessions
        self.settings = {"primary_label": "主账户", "secondary_label": "第二账户", "secondary": "", **(settings or {})}
        self.items = {"root": Item("root", "Nexora · 智能家庭助手", "", 0, "menu")}
        self.capabilities, self.aliases, self.sessions = {}, {}, {}
        if ttl <= 0 or max_sessions < 1:
            raise ValueError("Invalid session bounds")
        for catalog in catalogs:
            self._register(catalog)
        self.followups = Followups(self, clock, max_sessions=max_sessions)
        self._add_shortcuts()
        self.scenes = {}
        self.scene_aliases = {}
        self.opening_overlay=ContextVar("nexora_opening_menu",default=None)
        self.children = {key: tuple(sorted((x for x in self.items.values() if x.parent == key), key=lambda x: (x.order, x.id))) for key in self.items}

    def _add(self, item):
        if not ID.fullmatch(item.id) or item.id in self.items or item.parent not in self.items or self.items[item.parent].kind != "menu":
            raise ValueError("Duplicate ID or invalid parent: " + item.id)
        if not isinstance(item.order, int) or not item.name.strip() or len(item.name) > 150:
            raise ValueError("Invalid menu item")
        if item.kind == "menu":
            # Explicit aliases are global. Display names are optional shortcuts
            # only when globally unique; repeated generic labels are navigation-only.
            for alias in item.aliases:
                key = alias.strip().casefold()
                if not key or key in RESERVED or key.isdecimal() or key in self.aliases:
                    raise ValueError("Ambiguous alias: " + key)
                self.aliases[key] = item.id
        self.items[item.id] = item

    def _label(self, name):
        if not isinstance(name, str):
            raise ValueError("Invalid label")
        return name.replace("{primary_label}", self.settings["primary_label"]).replace("{secondary_label}", self.settings["secondary_label"] or "第二账户")

    def _register(self, catalog):
        if not isinstance(catalog, dict) or catalog.get("schema_version") != 1:
            raise ValueError("Unsupported schema")
        module = catalog["module"]
        mid = module["id"]
        icon = module.get("icon", "")
        if not isinstance(icon, str) or len(icon) > 16 or any(ch.isspace() or not ch.isprintable() for ch in icon):
            raise ValueError("Invalid module icon")
        self._add(Item(mid, self._label(module["name"]), "root", module["order"], "menu", (module["name"], *module.get("aliases", [])), icon))
        pending = list(catalog["categories"])
        while pending:
            ready = [x for x in pending if x.get("parent", mid) in self.items]
            if not ready:
                raise ValueError("Category cycle or missing parent")
            for x in ready:
                parent = x.get("parent", mid)
                if not x["id"].startswith(mid + ".") or not (parent == mid or parent.startswith(mid + ".")):
                    raise ValueError("Invalid category namespace")
                self._add(Item(x["id"], self._label(x["name"]), parent, x["order"], "menu", tuple(x.get("aliases", []))))
                pending.remove(x)
        for x in catalog["capabilities"]:
            if x.get("read_only") is not True or not x["id"].startswith(mid + ".") or not x["category"].startswith(mid + "."):
                raise ValueError("Invalid capability namespace or not read-only")
            if not isinstance(x["intent"], str) or not SLOT.fullmatch(x["intent"]):
                raise ValueError("Invalid intent")
            slots = x["slots"]
            if not isinstance(slots, dict) or not all(SLOT.fullmatch(k) and type(v) in (str, int) for k, v in slots.items()):
                raise ValueError("Invalid slots")
            validate_requirements(x)
            native_slots = x.get("native_slots", {})
            # Only the existing single-light query may resolve a local entity ID
            # from a strict recognition result. No generic wildcard slots.
            if native_slots and (native_slots != {"luxe_light_id": "light"} or x["intent"] != "LuxeLightQuery" or slots.get("light_query") not in {"single_state", "brightness", "temperature"} or "luxe_light_id" in slots or x.get("parameter")):
                raise ValueError("Invalid native slot binding")
            if not isinstance(native_slots, dict):
                raise ValueError("Invalid native slots")
            param = x.get("parameter")
            if x.get("parameter_year_offset", 0) not in (0, -1):
                raise ValueError("Invalid parameter year offset")
            if param is not None and param not in PARAMETERS:
                raise ValueError("Invalid parameter kind")
            allowed = set(PARAMETERS.get(param, ()))
            mapping = x.get("parameter_slots", {})
            if not isinstance(mapping, dict) or set(mapping) != allowed or len(set(mapping.values())) != len(mapping) or any(not isinstance(v, str) or not SLOT.fullmatch(v) or v in slots for v in mapping.values()):
                raise ValueError("Invalid parameter-to-slot mapping")
            fields = set()
            for _, field, spec, conversion in Formatter().parse(x["sentence"]):
                if field is not None:
                    if field not in allowed | {"secondary"} or spec or conversion:
                        raise ValueError("Invalid sentence placeholder")
                    fields.add(field)
            if fields - {"secondary"} != allowed:
                raise ValueError("Missing sentence parameter")
            self._add(Item(x["id"], self._label(x["name"]), x["category"], x["order"], "query"))
            self.capabilities[x["id"]] = dict(x)

    def _add_shortcuts(self):
        # Register implicit names only after ALL modules have been loaded.
        # Explicit aliases remain authoritative; ambiguous labels have no shortcut.
        for x in self.items.values():
            if x.kind != "menu" or x.id == "root":
                continue
            key = x.name.strip().casefold()
            if key not in RESERVED and not key.isdecimal() and sum(y.kind == "menu" and y.name.strip().casefold() == key for y in self.items.values()) == 1:
                self.aliases.setdefault(key, x.id)

    def install_scene_layout(self, rows):
        """Separate presentation nodes; original items/capabilities stay intact."""
        from .scene_menu import install
        install(self, rows)

    def navigation_alias(self, text, session=None):
        if self.scenes and (session is None or session.view=="scene"):
            projected=self.scene_aliases.get(text)
            if projected:
                return projected
            original=self.aliases.get(text)
            if original:
                module=original.split(".",1)[0]
                if "scene."+module not in self.items:
                    return original
            return None
        return self.aliases.get(text)

    def _item(self,item_id):
        overlay=self.opening_overlay.get()
        return overlay.items.get(item_id,self.items.get(item_id)) if overlay else self.items.get(item_id)

    def _children(self,node):
        overlay=self.opening_overlay.get()
        rows={x.id:x for x in self.children.get(node,())}
        if overlay:
            rows.update({x.id:x for x in overlay.items.values() if x.parent==node})
            for hidden in overlay.hidden:
                rows.pop(hidden,None)
        return tuple(sorted(rows.values(),key=lambda x:(x.order,x.id)))

    def _opening_key(self,node):
        overlay=self.opening_overlay.get()
        return overlay.key if overlay and node.startswith(OPENING_PARENT) else None

    def _parameter_cap(self, item_id):
        overlay=self.opening_overlay.get()
        if overlay and item_id in overlay.requests:
            return {}
        if item_id in self.scenes:
            return self.capabilities[self.scenes[item_id].members[0]]
        return self.capabilities[item_id]

    def _selected(self, item_id, params):
        overlay=self.opening_overlay.get()
        if overlay and item_id in overlay.requests:
            if params:
                raise ValueError("Unexpected opening parameters")
            return Reply(opening=overlay.requests[item_id])
        if item_id in self.scenes:
            return Reply(scene=item_id,params=tuple(sorted(params.items())))
        return self._query(item_id,params)

    def select_scene(self,key,scene_id,available):
        """Explicit natural language uses the same registered menu leaf."""
        self._prune()
        self.followups.clear(key)
        session=self.sessions.get(key)
        if session:
            session.pending=None
        if scene_id not in self.scenes or not self._available(scene_id,available):
            return Reply("该查询当前不可用，请发送 help。")
        param=self._parameter_cap(scene_id).get("parameter")
        if param:
            parent=self.items[scene_id].parent
            choices=[x.id for x in self.children[parent] if self._available(x.id,available)]
            self._render(key,parent,available,choices.index(scene_id)//PAGE_SIZE)
            self.sessions[key].pending=scene_id
            return Reply("请输入"+PROMPTS[param]+"，或发送0返回。")
        return self._selected(scene_id,{})

    def _prune(self):
        now = self.clock()
        for key, session in list(self.sessions.items()):
            if session.expires <= now:
                self.sessions.pop(key, None)

    def _available(self, item_id, available):
        item = self._item(item_id)
        if item is None:
            return False
        if item.kind=="opening_query":
            overlay=self.opening_overlay.get()
            return overlay is not None and item_id in overlay.requests
        if item.kind == "scene":
            return any(self._available(cid,available) for cid in self.scenes[item_id].members if cid not in self.scenes[item_id].supplements)
        if item.kind == "query":
            cap = self.capabilities[item_id]
            if "{secondary}" in cap["sentence"] and not self.settings["secondary"]:
                return False
            return available(cap)
        return any(self._available(x.id, available) for x in self._children(item_id))

    def _render(self, key, node, available, page=0):
        items = [x for x in self._children(node) if self._available(x.id, available)]
        page = max(0, min(page, max(0, (len(items)-1)//PAGE_SIZE)))
        shown = tuple(x.id for x in items[page*PAGE_SIZE:(page+1)*PAGE_SIZE])
        if key not in self.sessions and len(self.sessions) >= self.max_sessions:
            self.sessions.pop(min(self.sessions, key=lambda k:self.sessions[k].expires))
        prior=self.sessions.get(key)
        view="scene" if node=="scene" else "detail" if node=="root" else prior.view if prior else "scene" if self.scenes else "detail"
        if node.startswith("scene."):
            view="scene"
        self.sessions[key] = Session(node, page, self.clock()+self.ttl, shown, view=view, opening_key=self._opening_key(node))
        current = self._item(node)
        lines = [f"{current.icon} {current.name}" if current.icon else current.name, ""]
        for i, item_id in enumerate(shown, 1):
            item = self._item(item_id)
            lines.append(f"{i}. {item.icon} {item.name}" if item.icon else f"{i}. {item.name}")
        if not shown:
            lines.append("当前没有可用的查询能力，请检查意图库。")
        if page:
            lines.append("98. 上一页")
        if (page+1)*PAGE_SIZE < len(items):
            lines.append("99. 下一页")
        if node not in {"root","scene"}:
            lines.append("0. 返回上一级")
        return Reply("\n".join(lines + ["", FOOTER]))

    def _query(self, cap_id, params):
        cap = self.capabilities[cap_id]
        sentence = cap["sentence"].format(secondary=self.settings["secondary"], **params)
        slots = dict(cap["slots"])
        slots.update({cap["parameter_slots"][k]: v for k, v in params.items()})
        return Reply(capability=cap_id, sentence=sentence, slots=slots)

    def route(self, key, text, available=lambda cap: True, today=None):
        self._prune()
        t = text.strip().casefold().translate(TRANSLATE)
        s = self.sessions.get(key)
        spoken=t.rstrip("？?。！!").strip()
        if t in HELP:
            self.followups.clear(key)
            return self._render(key, "scene" if self.scenes else "root", available)
        if t in EXIT:
            self.sessions.pop(key, None)
            self.followups.clear(key)
            return Reply("已退出查询菜单。")
        if self.followups.has_clarification_choice(key,spoken):
            result=self.followups.route(key,spoken,available,today)
            if isinstance(result,Selection):
                if not self._available(result.capability,available):
                    return Reply("该查询当前不可用，请发送 help。")
                return self._query(result.capability,dict(result.params))
        node=self.navigation_alias(t,s)
        if node is not None:
            self.followups.clear(key)
            if not self._available(node, available):
                return Reply("该分类暂无已配置的查询能力，请发送 help。")
            if node in self.scenes:
                # A direct category shortcut is equivalent to selecting its
                # projected leaf; preserve a valid parent menu for 0/repeat.
                self._render(key,self.items[node].parent,available)
                session=self.sessions[key]
                if node not in session.shown:
                    return Reply("该查询当前不可用，请发送 help。")
                return self.route(key,str(session.shown.index(node)+1),available,today)
            return self._render(key, node, available)
        # A displayed dynamic device list is tied to the binding revision
        # and labels, not to a mutable ordinal in a later request.
        if s and s.node.startswith(OPENING_PARENT) and (
                t in BACK|NEXT|PREV or t.isdecimal() or PATH_RE.fullmatch(t)):
            if s.opening_key!=self._opening_key(s.node) or self._item(s.node) is None:
                self.sessions.pop(key,None)
                self.followups.clear(key)
                return Reply("开合设备配置已更新，请发送 help 刷新菜单。")
        if s and s.pending:
            if re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", t):
                return Reply("请先完成当前参数输入，或发送0返回。")
            if t in BACK:
                return self._render(key, s.node, available, s.page)
            if not re.fullmatch(r"[0-9-]+", t) and t not in NEXT | PREV:
                # A complete independent question remains usable during a date prompt.
                s.pending = None
                self.followups.clear(key)
                return None
            cap_id = s.pending
            if not self._available(cap_id, available):
                return self._render(key, s.node, available, s.page)
            try:
                cap = self._parameter_cap(cap_id)
                current = today or date.today()
                base_year = current.year - 1 if cap.get("parameter_year_offset") == -1 else current.year
                params = parse_parameter(cap["parameter"], t, current, base_year=base_year)
            except ValueError:
                return Reply("输入无效，请输入" + PROMPTS[self._parameter_cap(cap_id)["parameter"]] + "，或发送0返回。")
            s.pending = None
            s.expires = self.clock()+self.ttl
            return self._selected(cap_id, params)
        if re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", t):
            return self._path(key, t, available, today)
        if t not in BACK | NEXT | PREV and not (t.isascii() and t.isdigit()):
            result = self.followups.route(key, spoken, available,today)
            if isinstance(result,Selection):
                if not self._available(result.capability,available):
                    self.followups.clear(key)
                    return Reply("该查询当前不可用，请发送 help。")
                return self._query(result.capability,dict(result.params))
            if result in self.capabilities:
                return self._query(result, {})
            if isinstance(result, str):
                return Reply(result)
            self.followups.clear(key)
            return None
        if not s:
            return Reply("当前没有有效菜单，请发送 help。")
        if t in BACK:
            self.followups.clear(key)
            parent=self._item(s.node).parent or "root"
            if parent=="root" and s.view=="scene" and self.scenes:
                parent="scene"
            return self._render(key,parent,available)
        if t in NEXT | PREV:
            self.followups.clear(key)
            return self._render(key, s.node, available, s.page + (-1 if t in PREV else 1))
        if not CHOICE_RE.fullmatch(t) or int(t)>len(s.shown):
            return Reply("无效选项，请发送当前菜单中的数字，或发送 help。")
        cap_id = s.shown[int(t)-1]
        if not self._available(cap_id, available):
            return Reply("该查询已不可用，请发送 help 刷新菜单。")
        if self._item(cap_id).kind == "menu":
            self.followups.clear(key)
            return self._render(key, cap_id, available)
        self.followups.clear(key)
        s.expires = self.clock()+self.ttl
        param = self._parameter_cap(cap_id).get("parameter")
        if param:
            s.pending = cap_id
            return Reply("请输入" + PROMPTS[param] + "，或发送0返回。")
        return self._selected(cap_id, {})

    def _path(self, key, text, available, today):
        """Traverse the displayed snapshot first; validate the rest atomically."""
        parts = text.split(".")
        session = self.sessions.get(key)
        if session is None:
            return Reply("当前没有有效菜单，请发送 help。")
        if len(parts) > 10 or not PATH_RE.fullmatch(text):
            return Reply("无效数字路径，请使用1–20逐级选择。")
        original = replace(session)
        for i, part in enumerate(parts):
            s = self.sessions[key]
            n = int(part)-1
            if n >= len(s.shown):
                self.sessions[key] = original
                return Reply("无效数字路径，请按当前菜单选择。")
            item_id = s.shown[n]
            if not self._available(item_id, available):
                self.sessions[key] = original
                return Reply("该查询已不可用，请发送 help 刷新菜单。")
            if self._item(item_id).kind == "menu":
                result = self._render(key, item_id, available)
                continue
            if i != len(parts)-1:
                self.sessions[key] = original
                return Reply("无效数字路径，不能跨越查询或参数输入步骤。")
            self.followups.clear(key)
            return self.route(key, part, available, today)
        self.followups.clear(key)
        return result
