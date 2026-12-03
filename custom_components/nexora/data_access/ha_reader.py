"""Read-only HA state reader. Registry-backed identities cannot follow recycled names."""
from ..core.bindings import EntityRef
from .entity_reader import EntitySnapshot


class HAEntityReader:
    def __init__(self,states,registry):
        self._states=states
        self._registry=registry

    @classmethod
    def from_hass(cls,hass):
        from homeassistant.helpers import entity_registry
        return cls(hass.states,entity_registry.async_get(hass))

    def reference(self,entity_id):
        """Bind an explicitly configured name to its current stable identity."""
        entry=self._registry.async_get(entity_id)
        if entry is not None and entry.entity_id!=entity_id:
            raise ValueError("Registry identity mismatch")
        return EntityRef(entity_id,entry.id if entry else None)

    def _read(self,ref,attributes=None):
        if not isinstance(ref,EntityRef):
            raise ValueError("Invalid entity reference")
        if ref.registry_id:
            entry=self._registry.async_get(ref.registry_id)
            if (entry is None or entry.id!=ref.registry_id or entry.disabled_by is not None
                    or entry.entity_id.split(".",1)[0]!=ref.entity_id.split(".",1)[0]):
                return None
            resolved=EntityRef(entry.entity_id,entry.id,ref.attribute)
        else:
            # An unregistered ref cannot silently acquire a new registry identity.
            if self._registry.async_get(ref.entity_id) is not None:
                return None
            resolved=ref
        state=self._states.get(resolved.entity_id)
        if state is None or state.entity_id!=resolved.entity_id:
            return None
        attrs=state.attributes
        if attributes is not None:
            attrs={k:attrs[k] for k in attributes if k in attrs}
        return EntitySnapshot(resolved,state.state,attrs,
            getattr(state,"last_changed",None),getattr(state,"last_updated",None),
            getattr(state,"last_reported",None))

    async def async_read(self,ref):
        return self._read(ref)

    async def async_read_many(self,refs):
        if type(refs) is not tuple:
            raise ValueError("Immutable references required")
        # No await inside a batch: read one event-loop snapshot.
        return tuple(self._read(ref) for ref in refs)

    async def async_read_selected(self,refs,attributes):
        if type(refs) is not tuple or type(attributes) is not frozenset:
            raise ValueError("Immutable selection required")
        return tuple(self._read(ref,attributes) for ref in refs)

    def family_sources(self,refs,known_router=()):
        """Read dynamic Person membership and Wi-Fi state without yielding."""
        from ..providers.home.presence_sources import resolve_sources

        def platform(ref):
            if ref.registry_id is None:
                return None
            entry=self._registry.async_get(ref.registry_id)
            if (entry is None or entry.id!=ref.registry_id
                    or not entry.entity_id.startswith("device_tracker.")):
                return None
            return getattr(entry,"platform",None)

        def read(ref):
            return self._read(ref,frozenset(("device_trackers","source_type")))

        return resolve_sources(refs,read,self.reference,platform,known_router)
