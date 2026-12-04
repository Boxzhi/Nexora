"""Capture a minimal immutable HA registry inventory on the event loop."""
from dataclasses import dataclass
from collections.abc import Mapping
from ..core.bindings import EntityRef

def _text(v):
    return str(v) if v is not None else None

def _modes(raw):
    known={"onoff","brightness","color_temp","hs","xy","rgb","rgbw","rgbww","white"}
    if isinstance(raw,(list,tuple,set,frozenset)) and raw and all(isinstance(x,str) and x in known for x in raw):
        return frozenset(raw)
    return None

def _opening_pair(raw):
    """Only retain a semantic flag, never raw state values or arbitrary options."""
    if not isinstance(raw,(list,tuple)) or len(raw)!=2 or not all(isinstance(v,str) for v in raw):
        return False
    return frozenset(v.strip().casefold() for v in raw) in (
        frozenset(("open","closed")),frozenset(("opened","closed")),
        frozenset(("开着","关着")),frozenset(("打开","关闭")),
        frozenset(("已打开","已关闭")),frozenset(("开启","关闭")),
        frozenset(("开","关")),frozenset(("合上","打开")))

@dataclass(frozen=True, slots=True)
class AreaInfo:
    id: str
    name: str

@dataclass(frozen=True, slots=True)
class DeviceInfo:
    id: str
    name: str
    area_id: str | None
    manufacturer: str | None
    model: str | None
    model_id: str | None
    disabled: bool

@dataclass(frozen=True, slots=True)
class EntityInfo:
    ref: EntityRef
    name: str
    platform: str | None
    device_id: str | None
    area_id: str | None
    device_class: str | None
    unit: str | None
    category: str | None
    disabled: bool
    hidden: bool
    available: bool
    color_modes: frozenset[str] | None = None
    translation_key: str | None = None
    supported_features: int | None = None
    opening_pair: bool = False

    @property
    def domain(self):
        return self.ref.entity_id.split(".",1)[0]

@dataclass(frozen=True, slots=True)
class Inventory:
    entities: tuple[EntityInfo,...]
    devices: tuple[DeviceInfo,...]
    areas: tuple[AreaInfo,...]

    def __post_init__(self):
        for seq,kind in ((self.entities,EntityInfo),(self.devices,DeviceInfo),(self.areas,AreaInfo)):
            if type(seq) is not tuple or not all(isinstance(x,kind) for x in seq):
                raise ValueError("Invalid inventory")
        for keys in ([e.ref.entity_id for e in self.entities],
                     [e.ref.registry_id for e in self.entities if e.ref.registry_id],
                     [d.id for d in self.devices],[a.id for a in self.areas]):
            if len(set(keys))!=len(keys):
                raise ValueError("Duplicate registry identity")

def scan(entity_entries,device_entries,area_entries,states):
    """Retain minimal metadata and an opening enum flag, not raw readings or credentials."""
    areas=tuple(sorted((AreaInfo(a.id,a.name) for a in area_entries),key=lambda a:a.id))
    area_ids={a.id for a in areas}
    devices=tuple(sorted((DeviceInfo(d.id,d.name_by_user or d.name or d.id,
        d.area_id if d.area_id in area_ids else None,_text(d.manufacturer),
        _text(d.model),_text(getattr(d,"model_id",None)),d.disabled_by is not None)
        for d in device_entries),key=lambda d:d.id))
    dm={d.id:d for d in devices}
    sm={s.entity_id:s for s in states}
    result=[]
    registered=set()
    for e in entity_entries:
        registered.add(e.entity_id)
        s=sm.get(e.entity_id)
        attrs=s.attributes if s else {}
        d=dm.get(e.device_id)
        area=e.area_id or (d.area_id if d else None)
        caps=e.capabilities or {}
        modes=_modes(attrs.get("supported_color_modes")) if s and s.state in {"on","off"} else None
        if modes is None:
            modes=_modes(caps.get("supported_color_modes"))
        result.append(EntityInfo(EntityRef(e.entity_id,e.id),
            e.name or e.original_name or attrs.get("friendly_name") or e.entity_id,
            e.platform,e.device_id,area if area in area_ids else None,
            _text(e.device_class or e.original_device_class or attrs.get("device_class")),
            _text(e.unit_of_measurement or attrs.get("unit_of_measurement")),
            _text(e.entity_category),e.disabled_by is not None or bool(d and d.disabled),
            e.hidden_by is not None,bool(s and s.state not in {"unknown","unavailable",""}),modes,
            _text(getattr(e,"translation_key",None)),getattr(e,"supported_features",None),
            _opening_pair(attrs.get("options",caps.get("options"))) if e.entity_id.startswith("sensor.") else False))
    # YAML/template entities without registry entries are candidates only.
    for eid,s in sm.items():
        if eid in registered:
            continue
        attrs=s.attributes
        result.append(EntityInfo(EntityRef(eid),attrs.get("friendly_name") or eid,
            None,None,None,_text(attrs.get("device_class")),_text(attrs.get("unit_of_measurement")),
            None,False,False,s.state not in {"unknown","unavailable",""},
            _modes(attrs.get("supported_color_modes")) if s.state in {"on","off"} else None,
            opening_pair=_opening_pair(attrs.get("options")) if eid.startswith("sensor.") else False))
    return Inventory(tuple(sorted(result,key=lambda e:e.ref.entity_id)),devices,areas)

def async_scan(hass):
    """Synchronous snapshot called in HA's event loop; no network or service I/O."""
    from homeassistant.helpers import entity_registry as er, device_registry as dr, area_registry as ar
    return scan(er.async_get(hass).entities.values(),dr.async_get(hass).devices,
                ar.async_get(hass).areas.values(),hass.states.async_all())
