"""Immutable binding contracts. Discovery and persistence are separate."""
from dataclasses import dataclass
from enum import StrEnum
import re

from .targets import TargetRef, identifier


class BindingOrigin(StrEnum):
    MANUAL = "manual"
    CONFIRMED = "confirmed"
    ADAPTER = "adapter"
    METADATA = "metadata"
    LEGACY = "legacy"


class BindingDisposition(StrEnum):
    ACTIVE = "active"
    CANDIDATE = "candidate"
    EXCLUDED = "excluded"


@dataclass(frozen=True, slots=True)
class EntityRef:
    entity_id: str
    registry_id: str | None = None
    attribute: str | None = None

    def __post_init__(self):
        identifier(self.entity_id)
        if not re.fullmatch(r"[a-z][a-z0-9_]*\.[a-z0-9_]+", self.entity_id):
            raise ValueError("Invalid entity ID")
        for value in (self.registry_id, self.attribute):
            if value is not None:
                identifier(value)

    @property
    def identity(self):
        """Registry identity survives entity rename when available."""
        return ("registry", self.registry_id) if self.registry_id else ("entity", self.entity_id)


@dataclass(frozen=True, slots=True)
class RoleBinding:
    role: str
    entities: tuple[EntityRef, ...]

    def __post_init__(self):
        identifier(self.role)
        if type(self.entities) is not tuple or not self.entities:
            raise ValueError("Role requires immutable entity references")
        if not all(isinstance(e, EntityRef) for e in self.entities):
            raise ValueError("Invalid entity reference")
        identities = {(e.identity, e.attribute) for e in self.entities}
        if len(identities) != len(self.entities):
            raise ValueError("Duplicate role entity")


@dataclass(frozen=True, slots=True)
class DeviceBinding:
    target: TargetRef
    kind: str
    name: str
    adapter_id: str
    roles: tuple[RoleBinding, ...] = ()
    origin: BindingOrigin = BindingOrigin.METADATA
    disposition: BindingDisposition = BindingDisposition.CANDIDATE
    device_id: str | None = None
    area_id: str | None = None
    options: tuple[tuple[str, str | int | bool], ...] = ()
    excluded_refs: tuple[EntityRef, ...] = ()

    def __post_init__(self):
        if not isinstance(self.target, TargetRef):
            raise ValueError("Invalid binding target")
        for value in (self.kind, self.name, self.adapter_id):
            identifier(value)
        for value in (self.device_id, self.area_id):
            if value is not None:
                identifier(value)
        if not isinstance(self.origin, BindingOrigin) or not isinstance(self.disposition, BindingDisposition):
            raise ValueError("Invalid binding origin or disposition")
        if type(self.roles) is not tuple or not all(isinstance(r, RoleBinding) for r in self.roles):
            raise ValueError("Invalid roles")
        if len({r.role for r in self.roles}) != len(self.roles):
            raise ValueError("Duplicate role")
        if type(self.options) is not tuple or len(self.options)>32:
            raise ValueError("Invalid binding options")
        keys=set()
        for pair in self.options:
            if type(pair) is not tuple or len(pair)!=2:
                raise ValueError("Invalid binding option")
            key,value=pair
            identifier(key)
            if key in keys or type(value) not in (str,int,bool):
                raise ValueError("Invalid binding option")
            if type(value) is str and len(value)>1024:
                raise ValueError("Binding option too long")
            keys.add(key)
        object.__setattr__(self,"options",tuple(sorted(self.options)))
        if self.disposition == BindingDisposition.ACTIVE and not self.roles:
            raise ValueError("Active binding requires a role")
        if self.disposition == BindingDisposition.EXCLUDED and self.roles:
            raise ValueError("Excluded binding must not expose executable roles")
        if type(self.excluded_refs) is not tuple or not all(isinstance(e,EntityRef) for e in self.excluded_refs):
            raise ValueError("Invalid exclusion references")
        if self.excluded_refs and self.disposition != BindingDisposition.EXCLUDED:
            raise ValueError("Exclusion references require an excluded binding")
        if len({e.identity for e in self.excluded_refs})!=len(self.excluded_refs):
            raise ValueError("Duplicate exclusion reference")

    def entities_for(self, role: str) -> tuple[EntityRef, ...]:
        if self.disposition != BindingDisposition.ACTIVE:
            return ()
        return next((r.entities for r in self.roles if r.role == role), ())


@dataclass(frozen=True, slots=True)
class BindingSnapshot:
    revision: int
    bindings: tuple[DeviceBinding, ...] = ()

    def __post_init__(self):
        if type(self.revision) is not int or self.revision < 0:
            raise ValueError("Invalid binding revision")
        if type(self.bindings) is not tuple or not all(isinstance(b, DeviceBinding) for b in self.bindings):
            raise ValueError("Invalid binding snapshot")
        if len({b.target for b in self.bindings}) != len(self.bindings):
            raise ValueError("Duplicate target")

    def get(self, target: TargetRef) -> DeviceBinding | None:
        return next((b for b in self.bindings if b.target == target), None)

    def active(self, target: TargetRef) -> DeviceBinding | None:
        binding = self.get(target)
        return binding if binding and binding.disposition == BindingDisposition.ACTIVE else None
