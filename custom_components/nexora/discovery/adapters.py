"""Exact device signatures and explicit role matching.

No manufacturer-only, friendly-name or entity-id substring inference. Concrete
vendor signatures are registered only after their registry metadata is verified.
"""
from dataclasses import dataclass
from ..core.bindings import (BindingOrigin, BindingDisposition, DeviceBinding, RoleBinding)
from ..core.targets import TargetRef, TargetKind, identifier
from .scanner import Inventory

@dataclass(frozen=True, slots=True)
class RoleRule:
    role: str
    domain: str
    translation_key: str
    required: bool = True
    multiple: bool = False
    device_class: str | None = None

    def __post_init__(self):
        for value in (self.role,self.domain,self.translation_key):
            identifier(value)
        if type(self.required) is not bool or type(self.multiple) is not bool:
            raise ValueError("Invalid role rule")
        if self.device_class is not None:
            identifier(self.device_class)

    def matches(self,e):
        return (not e.disabled and not e.hidden and e.domain==self.domain
                and e.translation_key==self.translation_key
                and (self.device_class is None or e.device_class==self.device_class))

@dataclass(frozen=True, slots=True)
class AdapterRule:
    id: str
    kind: str
    manufacturer: str
    model: str
    platform: str
    roles: tuple[RoleRule,...]
    match_model_id: bool = True
    auto_confirm: bool = False

    def __post_init__(self):
        for value in (self.id,self.kind,self.manufacturer,self.model,self.platform):
            identifier(value)
        if (type(self.roles) is not tuple or not self.roles
                or not all(isinstance(r,RoleRule) for r in self.roles)
                or len({r.role for r in self.roles})!=len(self.roles)
                or not any(r.required for r in self.roles)):
            raise ValueError("Invalid adapter roles")
        if type(self.match_model_id) is not bool or type(self.auto_confirm) is not bool:
            raise ValueError("Invalid adapter policy")

    def matches(self,device):
        model=device.model_id if self.match_model_id else device.model
        return (not device.disabled and device.manufacturer is not None and model is not None
                and device.manufacturer.casefold()==self.manufacturer.casefold()
                and model.casefold()==self.model.casefold())

def discover_adapters(inventory: Inventory,rules: tuple[AdapterRule,...]=()):
    """Return bindings and non-identifying issue codes; no ambiguous activation."""
    if type(rules) is not tuple or not all(isinstance(r,AdapterRule) for r in rules):
        raise ValueError("Invalid adapter rules")
    if len({r.id for r in rules})!=len(rules):
        raise ValueError("Duplicate adapter rule")
    bindings,issues=[],[]
    for d in inventory.devices:
        matched=[r for r in rules if r.matches(d) and any(
            e.device_id==d.id and e.platform==r.platform and not e.disabled and not e.hidden
            for e in inventory.entities)]
        if len(matched)>1:
            issues.append("ambiguous_adapter")
            continue
        if not matched:
            continue
        rule=matched[0]
        entities=[e for e in inventory.entities if e.device_id==d.id and e.platform==rule.platform]
        roles=[]
        invalid=False
        for role in rule.roles:
            found=tuple(e.ref for e in entities if role.matches(e))
            if (role.required and not found) or (not role.multiple and len(found)>1):
                invalid=True
                break
            if found:
                roles.append(RoleBinding(role.role,found))
        if invalid:
            issues.append("missing_or_ambiguous_role")
            continue
        bindings.append(DeviceBinding(TargetRef(TargetKind.DEVICE,"device:"+d.id),
            rule.kind,d.name,rule.id,tuple(roles),BindingOrigin.ADAPTER,
            BindingDisposition.ACTIVE if rule.auto_confirm else BindingDisposition.CANDIDATE,
            d.id,d.area_id))
    return tuple(bindings),tuple(issues)
