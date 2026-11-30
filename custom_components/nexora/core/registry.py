"""An immutable registration snapshot. Availability cannot resolve ambiguity."""
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from .models import QueryRequest, QueryStep, QueryPlan
from .provider import CapabilitySpec


@dataclass(frozen=True, slots=True)
class CapabilityRegistry:
    revision: int
    capabilities: tuple[CapabilitySpec, ...]
    _by_id: Mapping = field(init=False, repr=False, compare=False)
    _by_meaning: Mapping = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        if type(self.revision) is not int or self.revision < 0:
            raise ValueError("Invalid registry revision")
        if type(self.capabilities) is not tuple:
            raise ValueError("Immutable capabilities required")
        by_id, by_meaning = {}, {}
        for spec in self.capabilities:
            if not isinstance(spec, CapabilitySpec) or spec.id in by_id:
                raise ValueError("Invalid or duplicate capability")
            # Overlapping semantics are conflicts even when one provider is offline.
            for prior in by_meaning.get(spec.meaning, ()):
                if set(prior.periods) & set(spec.periods):
                    raise ValueError("Overlapping capability semantics")
            by_id[spec.id] = spec
            by_meaning.setdefault(spec.meaning, []).append(spec)
        object.__setattr__(self, "_by_id", MappingProxyType(by_id))
        object.__setattr__(self, "_by_meaning", MappingProxyType(
            {k:tuple(v) for k,v in by_meaning.items()}))

    @classmethod
    def from_providers(cls, revision, registrations):
        """Validate provider ownership before publishing a registry snapshot."""
        specs = []
        seen = set()
        for provider_id, capabilities in registrations:
            from .targets import identifier
            identifier(provider_id)
            if provider_id in seen or type(capabilities) is not tuple:
                raise ValueError("Invalid or duplicate provider registration")
            seen.add(provider_id)
            for spec in capabilities:
                if not isinstance(spec, CapabilitySpec) or spec.provider_id != provider_id:
                    raise ValueError("Capability belongs to another provider")
                specs.append(spec)
        return cls(revision,tuple(specs))

    def resolve(self, request: QueryRequest) -> CapabilitySpec | None:
        if not isinstance(request, QueryRequest) or request.metric is None:
            return None
        candidates = self._by_meaning.get((request.family,request.target,request.metric),())
        matches = tuple(s for s in candidates if s.accepts(request))
        return matches[0] if len(matches) == 1 else None

    def validate_step(self, step: QueryStep) -> CapabilitySpec:
        spec = self._by_id.get(step.capability_id)
        if (spec is None or spec.provider_id != step.provider_id
                or self.resolve(step.request) != spec):
            raise ValueError("Unregistered or mismatched query step")
        return spec

    def validate_plan(self, plan: QueryPlan) -> None:
        if plan.registry_revision != self.revision:
            raise ValueError("Stale query registry")
        for step in plan.primary + plan.supplements:
            self.validate_step(step)
        # Stop rules may not suppress a different business target. Cross-target
        # policies need a future explicitly validated aggregate relation.
        by_id = {s.id:s for s in plan.primary + plan.supplements}
        for condition in plan.stop_conditions:
            trigger = by_id[condition.trigger_step_id].request
            for sid in condition.skip_step_ids:
                other = by_id[sid].request
                if (trigger.family,trigger.target) != (other.family,other.target):
                    raise ValueError("Cross-target stop rule")
