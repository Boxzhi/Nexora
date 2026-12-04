"""Read-only opening candidates; purpose is never confirmed by discovery."""
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
from ..core.bindings import EntityRef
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

def discover_openings(inventory, *, excluded=()):
    """Every eligible entity; no fixed area, quantity or automatic binding."""
    if not isinstance(inventory, Inventory):
        raise ValueError("Invalid inventory")
    excluded = tuple(excluded)
    if not all(isinstance(ref, EntityRef) for ref in excluded):
        raise ValueError("Invalid exclusions")
    ignored = {ref.identity for ref in excluded}
    result = []
    for entity in inventory.entities:
        if (entity.disabled or entity.hidden or entity.category == "diagnostic"
                or entity.platform == "group" or entity.ref.identity in ignored):
            continue
        if entity.domain == "cover" and entity.device_class in _CURTAINS:
            kind, purpose = OpeningKind.CURTAIN, None
        elif entity.domain == "binary_sensor" and entity.device_class in _CONTACTS:
            kind, purpose = OpeningKind.CONTACT, _CONTACTS[entity.device_class]
        else:
            continue
        result.append(OpeningCandidate(kind, entity.ref, entity.name,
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
