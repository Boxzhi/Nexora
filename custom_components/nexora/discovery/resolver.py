"""Resolve persisted identities without trusting recycled entity IDs."""
from dataclasses import dataclass, replace
from enum import StrEnum
from ..core.bindings import EntityRef,DeviceBinding,RoleBinding,BindingDisposition
from .scanner import Inventory

class ResolutionStatus(StrEnum):
    READY="ready"
    TEMPORARY="temporarily_unavailable"
    MISSING="missing"
    DISABLED="disabled"

@dataclass(frozen=True,slots=True)
class EntityResolution:
    requested: EntityRef
    resolved: EntityRef | None
    status: ResolutionStatus

class IdentityResolver:
    def __init__(self,inventory:Inventory):
        self._registry={e.ref.registry_id:e for e in inventory.entities if e.ref.registry_id}
        self._entity={e.ref.entity_id:e for e in inventory.entities}

    def resolve(self,ref:EntityRef)->EntityResolution:
        # Registry-backed references NEVER fall back to a recycled entity_id.
        e=self._registry.get(ref.registry_id) if ref.registry_id else self._entity.get(ref.entity_id)
        if e is None:
            return EntityResolution(ref,None,ResolutionStatus.MISSING)
        if e.disabled:
            return EntityResolution(ref,None,ResolutionStatus.DISABLED)
        status=ResolutionStatus.READY if e.available else ResolutionStatus.TEMPORARY
        return EntityResolution(ref,replace(e.ref,attribute=ref.attribute),status)

    def role(self,binding:DeviceBinding,role:str)->tuple[EntityResolution,...]:
        return tuple(self.resolve(e) for e in binding.entities_for(role))

    def renamed(self,binding:DeviceBinding)->DeviceBinding:
        """Update only verified registry names in memory; retain missing configuration."""
        if binding.disposition!=BindingDisposition.ACTIVE:
            return binding
        roles=[]
        for role in binding.roles:
            refs=[]
            for ref in role.entities:
                resolution=self.resolve(ref)
                refs.append(resolution.resolved if ref.registry_id and resolution.resolved else ref)
            roles.append(RoleBinding(role.role,tuple(refs)))
        return replace(binding,roles=tuple(roles))
