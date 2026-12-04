"""Versioned local storage for explicit binding snapshots.

HA Store supplies private atomic file writes. Verify the returned data because
HA may log a write error instead of raising it. No writes during Core shutdown.
"""
import asyncio
from ..core.bindings import (BindingSnapshot, DeviceBinding, RoleBinding, EntityRef,
                             BindingOrigin, BindingDisposition)
from ..core.targets import TargetRef, TargetKind, identifier
from .openings import validate_opening_snapshot

SCHEMA=1
MAX_BINDINGS=5000

def _fields(value,fields):
    if type(value) is not dict or set(value)!=set(fields.split()):
        raise ValueError("Invalid stored fields")
    return value

def _list(value,limit):
    if type(value) is not list or len(value)>limit:
        raise ValueError("Invalid stored list")
    return value

def encode(snapshot):
    if not isinstance(snapshot,BindingSnapshot) or len(snapshot.bindings)>MAX_BINDINGS:
        raise ValueError("Invalid snapshot")
    validate_opening_snapshot(snapshot)
    return {"schema":SCHEMA,"revision":snapshot.revision,"bindings":[
        {"target":{"kind":b.target.kind.value,"id":b.target.id},"kind":b.kind,
         "name":b.name,"adapter_id":b.adapter_id,"origin":b.origin.value,
         "disposition":b.disposition.value,"device_id":b.device_id,"area_id":b.area_id,
         "options":[list(v) for v in b.options],
         "excluded_refs":[{"entity_id":e.entity_id,"registry_id":e.registry_id,
                           "attribute":e.attribute} for e in b.excluded_refs],
         "roles":[{"role":r.role,"entities":[{"entity_id":e.entity_id,
             "registry_id":e.registry_id,"attribute":e.attribute} for e in r.entities]}
             for r in b.roles]} for b in snapshot.bindings]}

def decode(value):
    data=_fields(value,"schema revision bindings")
    if type(data["schema"]) is not int or data["schema"]!=SCHEMA:
        raise ValueError("Unsupported binding storage schema")
    result=[]
    for b in _list(data["bindings"],MAX_BINDINGS):
        _fields(b,"target kind name adapter_id origin disposition device_id area_id options roles excluded_refs")
        target=_fields(b["target"],"kind id")
        roles=[]
        for r in _list(b["roles"],128):
            _fields(r,"role entities")
            refs=tuple(EntityRef(**_fields(e,"entity_id registry_id attribute"))
                       for e in _list(r["entities"],256))
            roles.append(RoleBinding(r["role"],refs))
        options=tuple(tuple(_list(v,2)) for v in _list(b["options"],32))
        result.append(DeviceBinding(TargetRef(TargetKind(target["kind"]),target["id"]),
            b["kind"],b["name"],b["adapter_id"],tuple(roles),BindingOrigin(b["origin"]),
            BindingDisposition(b["disposition"]),b["device_id"],b["area_id"],options,
            tuple(EntityRef(**_fields(e,"entity_id registry_id attribute"))
                for e in _list(b["excluded_refs"],512))))
    return validate_opening_snapshot(BindingSnapshot(data["revision"],tuple(result)))

class BindingStorage:
    """Serialize updates; require a fresh read after ambiguous I/O."""
    def __init__(self,backend,writable=lambda:True):
        self._backend=backend
        self._writable=writable
        self._lock=asyncio.Lock()
        self._snapshot=None

    @property
    def snapshot(self):
        if self._snapshot is None:
            raise RuntimeError("Binding storage not loaded or requires reload")
        return self._snapshot

    async def async_load(self):
        async with self._lock:
            self._snapshot=None
            data=await self._backend.async_load()
            self._snapshot=BindingSnapshot(0) if data is None else decode(data)
            return self._snapshot

    async def async_commit(self,snapshot,*,expected_revision):
        async with self._lock:
            current=self.snapshot
            if type(expected_revision) is not int or expected_revision!=current.revision:
                raise ValueError("Stale binding revision")
            if not isinstance(snapshot,BindingSnapshot) or snapshot.revision!=current.revision+1:
                raise ValueError("Invalid next binding revision")
            if not self._writable():
                raise RuntimeError("Binding storage not writable")
            data=encode(snapshot)
            # Validate round-trip before touching disk.
            if decode(data)!=snapshot:
                raise ValueError("Invalid snapshot serialization")
            try:
                await self._backend.async_save(data)
                if not self._writable() or await self._backend.async_load()!=data:
                    raise OSError("Binding storage write not confirmed")
            except BaseException:
                # The disk may have changed even if the caller was cancelled.
                # Do not allow another stale write before an explicit reload.
                self._snapshot=None
                raise
            self._snapshot=snapshot
            return snapshot

def _binding_store(hass,entry_id):
    from homeassistant.helpers.storage import Store
    identifier(entry_id)
    if not entry_id.isascii() or not entry_id.replace("-","").replace("_","").isalnum():
        raise ValueError("Invalid config entry ID")
    return Store(hass,SCHEMA,"nexora.bindings."+entry_id,private=True,atomic_writes=True)

def create_storage(hass,entry_id):
    from homeassistant.core import CoreState
    return BindingStorage(_binding_store(hass,entry_id),lambda:hass.state in
        {CoreState.starting,CoreState.running})

async def async_remove_storage(hass,entry_id):
    """Remove exactly this entry's private store, even if it cannot decode."""
    await _binding_store(hass,entry_id).async_remove()
