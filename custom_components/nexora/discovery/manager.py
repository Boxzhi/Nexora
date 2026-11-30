"""Explicit binding choices override discovery. Automatic results are ephemeral."""
from dataclasses import dataclass,replace
from ..core.bindings import (BindingSnapshot,DeviceBinding,BindingOrigin,BindingDisposition,
                             RoleBinding)
from ..core.targets import TargetRef
from .scanner import Inventory

PRIORITY={BindingOrigin.MANUAL:5,BindingOrigin.CONFIRMED:4,BindingOrigin.ADAPTER:3,
          BindingOrigin.METADATA:2,BindingOrigin.LEGACY:1}

def refs(b):
    return tuple(e for r in b.roles for e in r.entities)

def identities(b):
    return {e.identity for e in refs(b)}

def duplicate(a,b):
    return a.kind==b.kind and bool(identities(a)&identities(b))

def _claims(chosen,other):
    if not (identities(chosen)&identities(other)):
        return False
    # Shared appliance lamp and independent lamp remain separate business
    # capabilities. Explicit sensor purposes suppress generic sensor candidates.
    return (chosen.kind==other.kind or other.kind.startswith("sensor_")
            or other.kind=="presence_source")

@dataclass(frozen=True,slots=True)
class DiscoveryView:
    snapshot: BindingSnapshot
    alternatives: tuple[DeviceBinding,...]
    issues: tuple[str,...]

def reconcile(saved:BindingSnapshot,proposals:tuple[DeviceBinding,...])->DiscoveryView:
    """Preserve explicit decisions. Never persist an automatic rescan."""
    if not isinstance(saved,BindingSnapshot) or type(proposals) is not tuple:
        raise ValueError("Invalid discovery inputs")
    if not all(isinstance(b,DeviceBinding) and b.origin not in
               {BindingOrigin.MANUAL,BindingOrigin.CONFIRMED} and
               b.disposition!=BindingDisposition.EXCLUDED for b in proposals):
        raise ValueError("Invalid automatic proposal")
    selected={b.target:b for b in saved.bindings}
    exclusions={e.identity for b in saved.bindings
                if b.disposition==BindingDisposition.EXCLUDED for e in b.excluded_refs}
    claimed=[b for b in saved.bindings if b.disposition==BindingDisposition.ACTIVE]
    alternatives=[]
    issues=[]
    grouped={}
    for b in proposals:
        if b.target in selected or identities(b)&exclusions or any(_claims(x,b) for x in claimed):
            alternatives.append(b)
            continue
        grouped.setdefault(b.target,[]).append(b)
    for target,items in sorted(grouped.items()):
        active=[b for b in items if b.disposition==BindingDisposition.ACTIVE]
        pool=active or items
        # Legacy purpose is preferred over a generic *candidate*, not over a
        # verified active metadata/adapter binding. Other candidates remain reviewable.
        def rank(b):
            return PRIORITY[b.origin] if active else (4 if b.origin==BindingOrigin.LEGACY else PRIORITY[b.origin])
        top=max(rank(b) for b in pool)
        winners=tuple(dict.fromkeys(b for b in pool if rank(b)==top))
        if len(winners)!=1:
            issues.append("ambiguous_binding")
            alternatives.extend(items)
            continue
        choice=winners[0]
        selected[target]=choice
        alternatives.extend(b for b in items if b!=choice)
    # Two separately discovered active targets with the same kind and source
    # must not both be counted. Prefer explicit decisions, otherwise leave
    # all conflicting automatic proposals for review.
    automatic=[b for t,b in selected.items() if saved.get(t) is None
               and b.disposition==BindingDisposition.ACTIVE]
    conflicts={item.target for i,b in enumerate(automatic) for other in automatic[i+1:]
               if duplicate(b,other) for item in (b,other)}
    for target in sorted(conflicts):
        alternatives.append(selected.pop(target))
        issues.append("duplicate_automatic_source")
    return DiscoveryView(BindingSnapshot(saved.revision,tuple(selected.values())),
                         tuple(alternatives),tuple(issues))

class BindingManager:
    def __init__(self,storage):
        self.storage=storage

    def _replace(self,binding,expected_revision):
        current=self.storage.snapshot
        if current.revision!=expected_revision:
            raise ValueError("Stale binding revision")
        return BindingSnapshot(current.revision+1,tuple(
            b for b in current.bindings if b.target!=binding.target)+(binding,))

    async def async_confirm(self,binding,inventory:Inventory,*,expected_revision,manual=False):
        if not isinstance(binding,DeviceBinding) or binding.disposition==BindingDisposition.EXCLUDED or not binding.roles:
            raise ValueError("Invalid binding confirmation")
        by_registry={e.ref.registry_id:e for e in inventory.entities if e.ref.registry_id}
        by_entity={e.ref.entity_id:e for e in inventory.entities}
        roles=[]
        for role in binding.roles:
            resolved=[]
            for ref in role.entities:
                entry=by_registry.get(ref.registry_id) if ref.registry_id else by_entity.get(ref.entity_id)
                if entry is None or entry.disabled:
                    raise ValueError("Binding entity absent or disabled")
                # A user may explicitly bind a hidden entity, never a disabled one.
                resolved.append(replace(entry.ref,attribute=ref.attribute))
            roles.append(RoleBinding(role.role,tuple(resolved)))
        result=replace(binding,roles=tuple(roles),origin=BindingOrigin.MANUAL if manual else BindingOrigin.CONFIRMED,
                       disposition=BindingDisposition.ACTIVE,excluded_refs=())
        for other in self.storage.snapshot.bindings:
            if other.target!=result.target and other.disposition==BindingDisposition.ACTIVE and duplicate(result,other):
                raise ValueError("Duplicate explicit business source")
        return await self.storage.async_commit(self._replace(result,expected_revision),
                                               expected_revision=expected_revision)

    async def async_exclude(self,binding,*,expected_revision):
        if not isinstance(binding,DeviceBinding):
            raise ValueError("Invalid exclusion")
        current=self.storage.snapshot.get(binding.target) or binding
        if current.disposition==BindingDisposition.EXCLUDED:
            refs_to_exclude=current.excluded_refs
        else:
            refs_to_exclude=tuple({e.identity:e for e in refs(current)}.values())
        result=replace(current,roles=(),options=(),origin=BindingOrigin.MANUAL,
                       disposition=BindingDisposition.EXCLUDED,excluded_refs=refs_to_exclude)
        return await self.storage.async_commit(self._replace(result,expected_revision),
                                               expected_revision=expected_revision)

    async def async_clear_override(self,target:TargetRef,*,expected_revision):
        current=self.storage.snapshot
        if current.revision!=expected_revision or current.get(target) is None:
            raise ValueError("Missing or stale override")
        result=BindingSnapshot(current.revision+1,tuple(b for b in current.bindings if b.target!=target))
        return await self.storage.async_commit(result,expected_revision=expected_revision)
