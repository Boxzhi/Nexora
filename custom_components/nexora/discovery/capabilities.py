"""Dynamic capability previews; never register an unimplemented live provider.

The native light provider will consume the same scope membership in stage 4.
Other providers supply their own role/adapter rules when implemented.
"""
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256

from ..core.bindings import BindingDisposition,BindingSnapshot
from ..core.provider import CapabilitySpec
from ..core.registry import CapabilityRegistry
from ..core.targets import TargetKind,TargetRef,identifier
from .resolver import IdentityResolver,ResolutionStatus
from .scanner import Inventory

DIM=frozenset({"brightness","color_temp","hs","xy","rgb","rgbw","rgbww","white"})
LIGHT_SCOPE_METRICS=(
    ("list_on","device_list"),("count_on","light_group_count"),
    ("list_off","device_list"),("count_off","light_group_count"),
    ("total","light_group_count"),("all_off","status"),("all_on","status"),
    ("offline","status"),("abnormal","status"))
LIGHT_FIXTURE_METRICS=(("single_state","status"),("brightness","brightness"),
                       ("temperature","color_temperature"))

class Availability(StrEnum):
    READY="ready"
    TEMPORARY="temporary"
    UNKNOWN="unknown"
    UNRESOLVED="unresolved"
    UNSUPPORTED="unsupported"
    NOT_CONFIGURED="not_configured"

@dataclass(frozen=True,slots=True)
class CapabilityPreview:
    spec:CapabilitySpec
    availability:Availability

    @property
    def visible(self):
        return self.availability not in {Availability.UNSUPPORTED,Availability.NOT_CONFIGURED}

@dataclass(frozen=True,slots=True)
class LightScope:
    target:TargetRef
    members:tuple[TargetRef,...]

@dataclass(frozen=True,slots=True)
class CapabilityCatalog:
    entries:tuple[CapabilityPreview,...]
    light_scopes:tuple[LightScope,...]=()
    issues:tuple[str,...]=()

    def registry(self,revision):
        """Static registry validation for tests; not the production Agent."""
        return CapabilityRegistry(revision,tuple(e.spec for e in self.entries))

def _spec(provider,family,target,metric,dimension):
    digest=sha256((target.kind.value+"\0"+target.id).encode()).hexdigest()
    return CapabilitySpec(f"native.{family}.{digest}.{metric}",provider,family,target,metric,dimension)

def _availability(resolutions):
    if not resolutions:
        return Availability.NOT_CONFIGURED
    if any(x.status in {ResolutionStatus.MISSING,ResolutionStatus.DISABLED} for x in resolutions):
        return Availability.UNRESOLVED
    if any(x.status==ResolutionStatus.TEMPORARY for x in resolutions):
        return Availability.TEMPORARY
    return Availability.READY

def generate_lights(snapshot:BindingSnapshot,inventory:Inventory)->CapabilityCatalog:
    resolver=IdentityResolver(inventory)
    infos={e.ref.identity:e for e in inventory.entities}
    areas={a.id for a in inventory.areas}
    entries,issues,fixtures=[],[],[]
    seen=set()
    for b in sorted(snapshot.bindings,key=lambda b:b.target):
        if b.kind!="light" or b.adapter_id!="ha.light" or b.disposition!=BindingDisposition.ACTIVE:
            continue
        refs=b.entities_for("light")
        if (b.target.kind!=TargetKind.FIXTURE or len(refs)!=1 or
                not refs[0].entity_id.startswith("light.") or refs[0].attribute is not None):
            issues.append("invalid_light_binding")
            continue
        ref=refs[0]
        resolution=resolver.resolve(ref)
        identity=resolution.resolved.identity if resolution.resolved else ref.identity
        if identity in seen:
            raise ValueError("Duplicate light source")
        seen.add(identity)
        info=infos.get(identity) if resolution.resolved else None
        modes=info.color_modes if info else None
        status=_availability((resolution,))
        for metric,dimension in LIGHT_FIXTURE_METRICS:
            quality=status
            if metric!="single_state":
                if modes is None and status==Availability.READY:
                    quality=Availability.UNKNOWN
                elif modes is not None and ((metric=="brightness" and not modes&DIM)
                        or (metric=="temperature" and "color_temp" not in modes)):
                    quality=Availability.UNSUPPORTED
            entries.append(CapabilityPreview(_spec("native.lights","lights",b.target,metric,dimension),quality))
        fixtures.append((b,status))
    scopes=[]
    if fixtures:
        scopes.append((TargetRef(TargetKind.HOME,"home"),fixtures))
        for area_id in sorted({b.area_id for b,_ in fixtures if b.area_id in areas}):
            scopes.append((TargetRef(TargetKind.AREA,area_id),
                           [(b,status) for b,status in fixtures if b.area_id==area_id]))
    memberships=[]
    for target,members in scopes:
        memberships.append(LightScope(target,tuple(b.target for b,_ in members)))
        statuses={s for _,s in members}
        status=(Availability.UNRESOLVED if Availability.UNRESOLVED in statuses else
                Availability.TEMPORARY if Availability.TEMPORARY in statuses else Availability.READY)
        for metric,dimension in LIGHT_SCOPE_METRICS:
            entries.append(CapabilityPreview(_spec("native.lights","lights",target,metric,dimension),status))
    return CapabilityCatalog(tuple(entries),tuple(memberships),tuple(issues))

@dataclass(frozen=True,slots=True)
class MetricRule:
    provider_id:str
    family:str
    kind:str
    adapter_ids:tuple[str,...]
    metric:str
    dimension:str
    required_roles:tuple[str,...]

    def __post_init__(self):
        for value in (self.provider_id,self.family,self.kind,self.metric,self.dimension):
            identifier(value)
        for values in (self.adapter_ids,self.required_roles):
            if type(values) is not tuple or not values:
                raise ValueError("Explicit metric rule scope required")
            for value in values:
                identifier(value)
            if len(set(values))!=len(values):
                raise ValueError("Duplicate rule scope")

def generate_role_capabilities(snapshot:BindingSnapshot,inventory:Inventory,
                               rules:tuple[MetricRule,...])->CapabilityCatalog:
    """Providers declare their own rules; discovery never fabricates support."""
    if type(rules) is not tuple or not all(isinstance(r,MetricRule) for r in rules):
        raise ValueError("Invalid capability rules")
    resolver=IdentityResolver(inventory)
    entries=[]
    for b in snapshot.bindings:
        if b.disposition!=BindingDisposition.ACTIVE:
            continue
        for rule in rules:
            if b.kind!=rule.kind or b.adapter_id not in rule.adapter_ids:
                continue
            resolved=[resolver.role(b,role) for role in rule.required_roles]
            status=(_availability(tuple(x for group in resolved for x in group))
                    if all(resolved) else Availability.NOT_CONFIGURED)
            entries.append(CapabilityPreview(_spec(rule.provider_id,rule.family,b.target,
                                                    rule.metric,rule.dimension),status))
    catalog=CapabilityCatalog(tuple(entries))
    catalog.registry(snapshot.revision)
    return catalog
