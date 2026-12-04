"""Read-only opening candidates; purpose is never confirmed by discovery."""
from dataclasses import dataclass, replace
from enum import StrEnum
from hashlib import sha256
import re
from ..core.bindings import (EntityRef, DeviceBinding, RoleBinding, BindingSnapshot,
                             BindingOrigin, BindingDisposition)
from ..core.targets import TargetKind, TargetRef, identifier
from .scanner import Inventory

class OpeningKind(StrEnum):
    CURTAIN = "curtain"
    CONTACT = "contact"

class OpeningPurpose(StrEnum):
    WINDOW = "window"
    DOOR = "door"
    LID = "lid"
    CABINET = "cabinet"
    DRAWER = "drawer"
    GARAGE = "garage"
    CUSTOM = "custom"

_CURTAINS = frozenset(("curtain", "blind", "shade"))
_CONTACTS = {"window": OpeningPurpose.WINDOW, "door": OpeningPurpose.DOOR,
             "garage_door": OpeningPurpose.GARAGE, "opening": None}

def target_for(kind, ref):
    if not isinstance(kind, OpeningKind) or not isinstance(ref, EntityRef) or ref.attribute is not None:
        raise ValueError("Invalid opening identity")
    identity = "\0".join(ref.identity).encode("utf-8")
    return TargetRef(TargetKind.DEVICE, "opening:" + kind.value + ":" + sha256(identity).hexdigest())

@dataclass(frozen=True, slots=True)
class OpeningCandidate:
    kind: OpeningKind
    ref: EntityRef
    name: str
    area_id: str | None
    device_id: str | None
    available: bool
    suggested_purpose: OpeningPurpose | None = None

    def __post_init__(self):
        target_for(self.kind, self.ref)
        identifier(self.name)
        for value in (self.area_id, self.device_id):
            if value is not None:
                identifier(value)
        if type(self.available) is not bool:
            raise ValueError("Invalid availability")
        domain = self.ref.entity_id.partition(".")[0]
        if self.kind == OpeningKind.CURTAIN:
            if domain != "cover" or self.suggested_purpose is not None:
                raise ValueError("Invalid curtain candidate")
        elif domain not in {"binary_sensor", "sensor"} or (self.suggested_purpose is not None and not isinstance(self.suggested_purpose, OpeningPurpose)):
            raise ValueError("Invalid contact candidate")

    @property
    def target(self):
        return target_for(self.kind, self.ref)

@dataclass(frozen=True, slots=True)
class ContactSemantics:
    purpose: OpeningPurpose
    open_value: str = "on"
    closed_value: str = "off"
    custom_purpose: str | None = None

    def __post_init__(self):
        if not isinstance(self.purpose, OpeningPurpose):
            raise ValueError("Invalid contact purpose")
        for value in (self.open_value, self.closed_value):
            identifier(value)
            if value in {"unknown", "unavailable"}:
                raise ValueError("Invalid state mapping")
        if self.open_value == self.closed_value:
            raise ValueError("Ambiguous state mapping")
        if self.purpose == OpeningPurpose.CUSTOM:
            identifier(self.custom_purpose)
        elif self.custom_purpose is not None:
            raise ValueError("Custom purpose requires custom role")

    def state(self, raw):
        if not isinstance(raw, str):
            return "unknown"
        if raw == self.open_value:
            return "open"
        if raw == self.closed_value:
            return "closed"
        return "unknown"

def candidate_name(entity):
    """Normalize only unconfirmed display metadata; leave identity untouched."""
    raw=entity.name
    if isinstance(raw,str):
        cleaned=" ".join("".join(" " if ord(c)<32 or ord(c)==127 else c for c in raw).split())
        if cleaned:
            return cleaned[:256].rstrip()
    return entity.ref.entity_id

def _eligible(e):
    return not (e.disabled or e.hidden or e.category=="diagnostic" or e.platform=="group")

def _metadata(e):
    return " ".join((e.ref.entity_id,e.name or "",e.translation_key or "")).casefold()

def _airer(e,devices):
    d=devices.get(e.device_id)
    model=" ".join(((d.model or ""),(d.model_id or ""))) if d else ""
    return bool(re.search(r"(?:^|[_.\s])airer(?:[_.\s]|$)|drying[_\s-]*rack|晾衣[架机]",_metadata(e)+" "+model.casefold()))

def _contact_eligible(e):
    if e.domain not in ("sensor","binary_sensor") or e.unit:
        return False
    meta=_metadata(e)
    # Appliance door/lock telemetry and lock-bolt enum are separate modules.
    if re.search(r"筒门|washer[_\s.]*door|doorstatus|已上锁|lock[_\s.]*state|loock.*door_state|门锁状态",meta):
        return False
    if e.domain=="binary_sensor":
        return e.device_class in _CONTACTS or (
            not e.device_class and bool(re.search(r"contact|opening|window[_\s]*state|door[_\s]*state|门磁|门窗|开合|柜门|抽屉|马桶盖",meta)))
    return e.device_class in (None,"","enum") and (
        e.opening_pair or bool(re.search(r"contact[_\s]*state|contact[_\s]*sensor|opening[_\s]*state|window[_\s]*state|门磁|门窗.*(?:状态|开合)|开合状态|柜门状态|抽屉状态|马桶盖状态",meta)))

def _curtain_pairs(inventory):
    """Exact same-device alias pair only, never collapse independent channels."""
    by_id={e.ref.entity_id:e for e in inventory.entities if e.domain=="cover" and _eligible(e)}
    pairs=[]
    for eid,e in by_id.items():
        newer=by_id.get(eid+"_curtain")
        if (newer and e.device_id and e.device_id==newer.device_id
                and e.device_class==newer.device_class=="curtain"
                and candidate_name(e)==candidate_name(newer)):
            pairs.append((e,newer))
    return tuple(pairs)

def discover_openings(inventory, *, excluded=()):
    """Every eligible entity; no fixed area, quantity or automatic binding."""
    if not isinstance(inventory, Inventory):
        raise ValueError("Invalid inventory")
    excluded = tuple(excluded)
    if not all(isinstance(ref, EntityRef) for ref in excluded):
        raise ValueError("Invalid exclusions")
    ignored = {ref.identity for ref in excluded}
    result = []
    devices={d.id:d for d in inventory.devices}
    aliases={old.ref.identity for old,new in _curtain_pairs(inventory)}
    for entity in inventory.entities:
        if not _eligible(entity) or entity.ref.identity in ignored or entity.ref.identity in aliases:
            continue
        if entity.domain == "cover" and entity.device_class in _CURTAINS and not _airer(entity,devices):
            kind, purpose = OpeningKind.CURTAIN, None
        elif _contact_eligible(entity) and (entity.domain=="binary_sensor" and entity.device_class in _CONTACTS or entity.domain=="sensor" and entity.opening_pair):
            kind, purpose = OpeningKind.CONTACT, _CONTACTS.get(entity.device_class)
        else:
            continue
        result.append(OpeningCandidate(kind, entity.ref, candidate_name(entity),
                                      entity.area_id, entity.device_id,
                                      entity.available, purpose))
    return tuple(sorted(result, key=lambda c: (c.kind.value, c.area_id or "", c.name, c.target.id)))

def validate_unique(candidates):
    identities = set()
    for candidate in candidates:
        if not isinstance(candidate, OpeningCandidate):
            raise ValueError("Invalid opening candidate")
        if candidate.ref.identity in identities:
            raise ValueError("Duplicate opening entity")
        identities.add(candidate.ref.identity)


_DYNAMIC_ADAPTER = "native.opening"
_LEGACY_CURTAINS = frozenset("home.curtain."+n for n in ("主卧","次卧","客餐厅"))
_LEGACY_LID = "home.lid"
_PURPOSE_OPTIONS = frozenset(("purpose","open_value","closed_value","custom_purpose"))
_COMMON_OPTIONS = frozenset(("include_overview","include_safety","legacy_target","event_strategy"))

def legacy_opening_group(cid):
    return cid in (_LEGACY_CURTAINS|{_LEGACY_LID})

def is_opening_binding(binding):
    return (binding.target.id.startswith("opening:") or
            binding.adapter_id == _DYNAMIC_ADAPTER or
            binding.kind.startswith("opening."))

def opening_binding(candidate, *, name=None, semantics=None, origin=BindingOrigin.CONFIRMED,
                    include_overview=True, include_safety=False):
    """Build an explicit decision, never called merely by discovery."""
    if not isinstance(candidate, OpeningCandidate) or origin not in (BindingOrigin.CONFIRMED, BindingOrigin.MANUAL):
        raise ValueError("Explicit opening decision required")
    if type(include_overview) is not bool or type(include_safety) is not bool:
        raise ValueError("Invalid opening flags")
    options = {"include_overview":include_overview,"include_safety":include_safety}
    role = "cover" if candidate.kind == OpeningKind.CURTAIN else "contact"
    if candidate.kind == OpeningKind.CONTACT:
        if not isinstance(semantics, ContactSemantics):
            raise ValueError("Explicit contact purpose and state mapping required")
        options.update(purpose=semantics.purpose.value,open_value=semantics.open_value,
                       closed_value=semantics.closed_value)
        if semantics.custom_purpose is not None:
            options["custom_purpose"]=semantics.custom_purpose
    elif semantics is not None or include_safety:
        raise ValueError("Invalid curtain semantics")
    result=DeviceBinding(candidate.target,"opening."+candidate.kind.value,
                         candidate.name if name is None else name,_DYNAMIC_ADAPTER,
                         (RoleBinding(role,(candidate.ref,)),),origin,
                         BindingDisposition.ACTIVE,candidate.device_id,candidate.area_id,
                         tuple(options.items()))
    return validate_opening_binding(result)

def validate_opening_binding(binding):
    """Validate persisted dynamic records before storage or execution."""
    if not isinstance(binding, DeviceBinding) or binding.adapter_id != _DYNAMIC_ADAPTER:
        raise ValueError("Invalid opening binding")
    kind=OpeningKind(binding.kind.removeprefix("opening."))
    if binding.kind!="opening."+kind.value or binding.target.kind!=TargetKind.DEVICE:
        raise ValueError("Invalid opening identity")
    if binding.origin not in (BindingOrigin.CONFIRMED,BindingOrigin.MANUAL):
        raise ValueError("Unconfirmed opening binding")
    options=dict(binding.options)
    if set(options)-(_COMMON_OPTIONS|_PURPOSE_OPTIONS):
        raise ValueError("Unknown opening option")
    for key in ("include_overview","include_safety"):
        if type(options.get(key)) is not bool:
            raise ValueError("Invalid opening flags")
    legacy=options.get("legacy_target")
    if legacy is not None and legacy not in (_LEGACY_CURTAINS|{_LEGACY_LID}):
        raise ValueError("Invalid legacy opening target")
    if legacy is not None and ((kind==OpeningKind.CURTAIN)!=(legacy in _LEGACY_CURTAINS)):
        raise ValueError("Legacy opening kind mismatch")
    if kind==OpeningKind.CURTAIN:
        if set(options)&_PURPOSE_OPTIONS or options["include_safety"] or "event_strategy" in options:
            raise ValueError("Invalid curtain options")
    else:
        ContactSemantics(OpeningPurpose(options.get("purpose")),options.get("open_value"),
                         options.get("closed_value"),options.get("custom_purpose"))
    role="cover" if kind==OpeningKind.CURTAIN else "contact"
    domains={"cover"} if kind==OpeningKind.CURTAIN else {"sensor","binary_sensor"}
    if binding.disposition==BindingDisposition.EXCLUDED:
        if len(binding.excluded_refs) not in (1,2):
            raise ValueError("Invalid opening exclusion")
        ref=binding.excluded_refs[0]
        if "event_strategy" in options:
            if (kind!=OpeningKind.CONTACT or legacy!=_LEGACY_LID or options.get("purpose")!="lid"
                    or options["event_strategy"]!="legacy_lid" or len(binding.excluded_refs)!=2
                    or not binding.excluded_refs[1].entity_id.startswith("event.")
                    or binding.excluded_refs[1].attribute is not None):
                raise ValueError("Invalid excluded lid event")
        elif len(binding.excluded_refs)!=1:
            raise ValueError("Unexpected excluded event")
    elif binding.disposition==BindingDisposition.ACTIVE:
        refs=binding.entities_for(role)
        if len(refs)!=1:
            raise ValueError("Invalid primary opening role")
        ref=refs[0]
        roles={r.role for r in binding.roles}
        if roles not in ({role},{role,"lid_event"}):
            raise ValueError("Unexpected opening role")
        events=binding.entities_for("lid_event")
        if events:
            if (kind!=OpeningKind.CONTACT or legacy!=_LEGACY_LID or
                options.get("purpose")!="lid" or options.get("event_strategy")!="legacy_lid" or
                len(events)!=1 or not events[0].entity_id.startswith("event.") or events[0].attribute is not None):
                raise ValueError("Invalid legacy lid event")
        elif "event_strategy" in options:
            raise ValueError("Missing legacy lid event")
    else:
        raise ValueError("Candidate cannot be persisted as opening decision")
    if ref.entity_id.partition(".")[0] not in domains or binding.target!=target_for(kind,ref):
        raise ValueError("Invalid opening entity identity")
    return binding

def validate_opening_snapshot(snapshot):
    if not isinstance(snapshot, BindingSnapshot):
        raise ValueError("Invalid opening snapshot")
    claimed=set()
    aliases=set()
    legacy_refs=legacy_opening_refs(snapshot)
    for b in snapshot.bindings:
        if not is_opening_binding(b):
            continue
        validate_opening_binding(b)
        alias=dict(b.options).get("legacy_target")
        if alias:
            if alias in aliases or any(x.target.id=="native:"+alias and x.disposition==BindingDisposition.ACTIVE for x in snapshot.bindings):
                raise ValueError("Duplicate legacy opening alias")
            aliases.add(alias)
        refs=b.excluded_refs if b.disposition==BindingDisposition.EXCLUDED else tuple(
            ref for role in b.roles for ref in role.entities)
        for ref in refs:
            if ref.identity in claimed or ref.identity in legacy_refs:
                raise ValueError("Duplicate opening source")
            claimed.add(ref.identity)
    return snapshot

def plan_opening_migration(snapshot):
    """Pure, idempotent replacement of confirmed v1.0.0 opening roles.

    No writes or inventory inference. Empty exclusions and event-only lid
    decisions remain legacy records so no configuration is silently lost.
    Activation must wait for dynamic projection and query support.
    """
    validate_opening_snapshot(snapshot)
    rows=[]
    for b in snapshot.bindings:
        cid=b.target.id.removeprefix("native:")
        if b.target.id!="native:"+cid or cid not in (_LEGACY_CURTAINS|{_LEGACY_LID}):
            rows.append(b)
            continue
        if (b.kind!="provider."+cid or b.adapter_id!="native.role" or
            b.target.kind!=TargetKind.DEVICE or b.origin not in (BindingOrigin.CONFIRMED,BindingOrigin.MANUAL)):
            raise ValueError("Invalid legacy opening identity")
        kind=OpeningKind.CONTACT if cid==_LEGACY_LID else OpeningKind.CURTAIN
        role="contact" if kind==OpeningKind.CONTACT else "cover"
        legacy_options=dict(b.options)
        if (kind==OpeningKind.CONTACT and (set(legacy_options)-{"invert_contact"} or
                legacy_options.get("invert_contact",True) is not True)) or (kind==OpeningKind.CURTAIN and legacy_options):
            raise ValueError("Unexpected legacy opening options")
        if b.disposition==BindingDisposition.EXCLUDED:
            rows.append(b)
            continue
        if b.disposition!=BindingDisposition.ACTIVE:
            raise ValueError("Unexpected persisted legacy candidate")
        refs=b.entities_for(role)
        if not refs and kind==OpeningKind.CONTACT and b.entities_for("lid_event"):
            rows.append(b)
            continue
        if len(refs)!=1:
            raise ValueError("Invalid legacy opening primary role")
        allowed={role,"lid_event"} if kind==OpeningKind.CONTACT else {role}
        if {r.role for r in b.roles}-allowed:
            raise ValueError("Unexpected legacy opening roles")
        ref=refs[0]
        candidate=OpeningCandidate(kind,ref,b.name,b.area_id,b.device_id,False)
        semantics=ContactSemantics(OpeningPurpose.LID,"关着","开着") if kind==OpeningKind.CONTACT else None
        migrated=opening_binding(candidate,semantics=semantics,origin=b.origin)
        options=dict(migrated.options)
        options["legacy_target"]=cid
        if b.entities_for("lid_event"):
            options["event_strategy"]="legacy_lid"
        migrated=replace(migrated,roles=b.roles,options=tuple(options.items()))
        rows.append(validate_opening_binding(migrated))
    bindings=tuple(rows)
    if bindings==snapshot.bindings:
        return snapshot
    return validate_opening_snapshot(BindingSnapshot(snapshot.revision+1,bindings))

async def commit_opening_migration(storage, *, expected_revision):
    """Explicit atomic migration transaction used on first v1.1 load."""
    current=storage.snapshot
    if type(expected_revision) is not int or current.revision!=expected_revision:
        raise ValueError("Stale opening migration revision")
    planned=plan_opening_migration(current)
    if planned==current:
        return current
    return await storage.async_commit(planned,expected_revision=expected_revision)


MANAGERS={"opening_manager_curtain":OpeningKind.CURTAIN,
          "opening_manager_contact":OpeningKind.CONTACT}

def legacy_opening_refs(snapshot):
    """Do not offer a second binding while legacy roles are still active."""
    return {e.identity for b in snapshot.bindings
            if b.target.id.startswith("native:") and
            b.target.id.removeprefix("native:") in (_LEGACY_CURTAINS|{_LEGACY_LID})
            for e in (b.excluded_refs if b.disposition==BindingDisposition.EXCLUDED
                      else tuple(e for r in b.roles for e in r.entities))}

def selectable_openings(inventory,kind,*,manual=False,retained=()):
    """Filter suggestions; explicitly retained existing identities remain editable."""
    if not isinstance(kind,OpeningKind):
        raise ValueError("Invalid opening kind")
    found={c.target:c for c in discover_openings(inventory) if c.kind==kind}
    devices={d.id:d for d in inventory.devices}
    aliases={old.ref.identity for old,new in _curtain_pairs(inventory)}
    retained=set(retained)
    for e in inventory.entities:
        if not _eligible(e):
            continue
        keep=e.ref.identity in retained and (
            e.domain=="cover" if kind==OpeningKind.CURTAIN else e.domain in ("sensor","binary_sensor"))
        permitted=manual and ((
            e.domain=="cover" and e.device_class in (None,"","shutter")
            and not _airer(e,devices) and e.ref.identity not in aliases
            and bool(re.search(r"curtain|blind|shade|shutter|窗帘|百叶|卷帘|遮阳",_metadata(e))))
            if kind==OpeningKind.CURTAIN else _contact_eligible(e))
        if keep or permitted:
            c=OpeningCandidate(kind,e.ref,candidate_name(e),e.area_id,e.device_id,e.available)
            found.setdefault(c.target,c)
    return tuple(sorted(found.values(),key=lambda c:(c.name,c.ref.entity_id)))

def opening_choices(snapshot,inventory,kind,*,manual=False):
    blocked=legacy_opening_refs(snapshot)
    saved={b.target.id:b for b in snapshot.bindings if is_opening_binding(b)
           and b.kind=="opening."+kind.value}
    # Do not offer telemetry already owned by the lock or appliance modules.
    blocked.update(e.identity for b in snapshot.bindings
        if b.target.id in ("native:home.lock","native:appliance.w","native:appliance.a")
        for e in (b.excluded_refs if b.disposition==BindingDisposition.EXCLUDED
                  else tuple(e for r in b.roles for e in r.entities)))
    occupied=blocked|{e.identity for b in saved.values()
        for e in (b.excluded_refs if b.disposition==BindingDisposition.EXCLUDED
                  else tuple(e for r in b.roles for e in r.entities))}
    if kind==OpeningKind.CURTAIN:
        for old,new in _curtain_pairs(inventory):
            if old.ref.identity in occupied or new.ref.identity in occupied:
                blocked.update((old.ref.identity,new.ref.identity))
    candidates={c.target.id:c for c in selectable_openings(inventory,kind,manual=manual)
                if c.ref.identity not in blocked and c.target.id not in saved}
    return saved,candidates

def retained_opening_refs(old,kind):
    if old is None:
        return ()
    return tuple(e.identity for e in old.entities_for("cover" if kind==OpeningKind.CURTAIN else "contact"))
