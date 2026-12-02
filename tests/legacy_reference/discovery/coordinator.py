"""Opt-in discovery lifecycle; not wired into the legacy Agent yet."""
import asyncio
from dataclasses import dataclass
from collections.abc import Mapping

from ..core.bindings import BindingSnapshot
from ..core.registry import CapabilityRegistry
from .adapters import discover_adapters
from .classifier import classify_inventory
from .legacy_import import import_templates
from .manager import BindingManager,reconcile
from .resolver import IdentityResolver
from .capabilities import CapabilityCatalog,generate_lights,generate_role_capabilities
from .scanner import Inventory
from .storage import create_storage
from .watcher import create_watcher

@dataclass(frozen=True,slots=True)
class DiscoveryState:
    revision:int
    inventory:Inventory
    bindings:BindingSnapshot
    catalog:CapabilityCatalog
    alternatives:tuple
    issues:tuple[str,...]
    provider_roles:object|None=None

class DiscoveryCoordinator:
    def __init__(self,storage,watcher_factory,*,legacy_sources=None,adapter_rules=(),metric_rules=(),provider_preview=False,adapter_targets=()):
        if legacy_sources is not None and not isinstance(legacy_sources,Mapping):
            raise ValueError("Invalid local template mapping")
        self.storage=storage
        self.manager=BindingManager(storage)
        self._legacy_sources=dict(legacy_sources or {})
        self._adapter_rules=adapter_rules
        self._metric_rules=metric_rules
        self._provider_preview=provider_preview
        self._adapter_targets=adapter_targets
        self._watcher=watcher_factory(self._on_inventory)
        self._lock=asyncio.Lock()
        self._state=None
        self._revision=0
        self._running=False

    @property
    def state(self):
        if not self._running or self._state is None:
            raise RuntimeError("Discovery unavailable")
        # An uncertain storage write invalidates old binding decisions.
        if self.storage.snapshot.revision!=self._state.bindings.revision:
            raise RuntimeError("Discovery binding revision is stale")
        return self._state

    def _publish(self,inventory):
        saved=self.storage.snapshot
        resolver=IdentityResolver(inventory)
        effective_saved=BindingSnapshot(saved.revision,tuple(resolver.renamed(b) for b in saved.bindings))
        adapters,adapter_issues=discover_adapters(inventory,self._adapter_rules)
        imported=import_templates(self._legacy_sources,inventory)
        view=reconcile(effective_saved,classify_inventory(inventory)+adapters+imported.bindings)
        lights=generate_lights(view.snapshot,inventory)
        other=generate_role_capabilities(view.snapshot,inventory,self._metric_rules)
        catalog=CapabilityCatalog(lights.entries+other.entries,lights.light_scopes,
                                  lights.issues+other.issues)
        revision=self._revision+1
        # Validate all provider meanings together before replacing a good view.
        CapabilityRegistry(revision,tuple(e.spec for e in catalog.entries))
        provider_roles=None
        if self._provider_preview:
            from .provider_role_templates import discover_provider_roles
            provider_roles=discover_provider_roles(inventory,legacy_sources=self._legacy_sources,
                adapters=adapters,adapter_targets=self._adapter_targets)
        state=DiscoveryState(revision,inventory,view.snapshot,catalog,view.alternatives,
                              view.issues+adapter_issues+imported.issues+catalog.issues,provider_roles)
        self._state=state
        self._revision=revision
        return state

    def _on_inventory(self,inventory,generation):
        if self._running:
            self._publish(inventory)

    async def async_start(self):
        async with self._lock:
            if self._running:
                raise RuntimeError("Discovery already running")
            await self.storage.async_load()
            try:
                inventory=self._watcher.start()
                self._running=True
                return self._publish(inventory)
            except BaseException:
                self._running=False
                self._state=None
                self._watcher.close()
                raise

    async def async_close(self):
        async with self._lock:
            self._running=False
            self._state=None
            self._watcher.close()

    async def _change(self,operation,*args,expected_revision,**kwargs):
        async with self._lock:
            _=self.state
            if self._watcher.last_error:
                raise RuntimeError("Registry refresh unresolved")
            try:
                await operation(*args,expected_revision=expected_revision,**kwargs)
                return self._publish(self._watcher.inventory)
            except BaseException:
                # If disk changed but publication failed, never serve the old
                # view as current. A close/start reload is required.
                try:
                    if self.storage.snapshot.revision!=self._state.bindings.revision:
                        self._state=None
                except (RuntimeError,AttributeError):
                    self._state=None
                raise

    async def async_confirm(self,binding,*,expected_revision,manual=False):
        # Capture after acquiring the update lock. A pending registry event
        # or rename can otherwise leave the confirmation using a stale snapshot.
        async def confirm_current(selected,*,expected_revision,manual):
            inventory=self._watcher.refresh_now()
            return await self.manager.async_confirm(selected,inventory,
                expected_revision=expected_revision,manual=manual)
        return await self._change(confirm_current,binding,
                                  expected_revision=expected_revision,manual=manual)

    async def async_exclude(self,binding,*,expected_revision):
        return await self._change(self.manager.async_exclude,binding,expected_revision=expected_revision)

    async def async_clear_override(self,target,*,expected_revision):
        return await self._change(self.manager.async_clear_override,target,expected_revision=expected_revision)

def create_coordinator(hass,entry_id,**kwargs):
    return DiscoveryCoordinator(create_storage(hass,entry_id),
        lambda on_change:create_watcher(hass,on_change),**kwargs)
