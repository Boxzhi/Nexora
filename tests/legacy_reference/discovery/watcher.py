"""Coalesced structural registry refresh, with explicit shutdown."""
import asyncio
from dataclasses import replace
from .scanner import Inventory,async_scan,_modes

def retain_modes(previous:Inventory,current:Inventory)->Inventory:
    old={e.ref.registry_id:e.color_modes for e in previous.entities
         if e.ref.registry_id and e.color_modes}
    return replace(current,entities=tuple(
        replace(e,color_modes=old[e.ref.registry_id])
        if e.ref.registry_id in old and e.color_modes is None and e.domain=="light"
        else e for e in current.entities))

def structural_state_change(data):
    """Ordinary on/off, brightness and availability events do not rescan."""
    old,new=data.get("old_state"),data.get("new_state")
    if old is None or new is None:
        return old is not new
    for key in ("device_class","unit_of_measurement","friendly_name"):
        # Do not interpret disappearing metadata during disconnect as a change.
        value=new.attributes.get(key)
        if value is not None and value!=old.attributes.get(key):
            return True
    modes=_modes(new.attributes.get("supported_color_modes"))
    return bool(modes and modes!=_modes(old.attributes.get("supported_color_modes")))

class RegistryWatcher:
    """Event-loop owned; inject subscriptions for unit tests and HA boundary."""
    def __init__(self,scan,subscribe,on_change,*,delay=0.25,schedule=None):
        if not 0<=delay<=5:
            raise ValueError("Invalid discovery refresh delay")
        self._scan=scan
        self._subscribe=subscribe
        self._on_change=on_change
        self._delay=delay
        self._schedule=schedule
        self._unsubscribers=[]
        self._pending=None
        self._running=False
        self.inventory=None
        self.generation=0
        self.last_error=None

    def start(self):
        if self._running:
            raise RuntimeError("Registry watcher already started")
        self._running=True
        try:
            current=self._scan()
            if not isinstance(current,Inventory):
                raise ValueError("Invalid inventory")
            self._unsubscribers.extend(self._subscribe(self.notify))
            self.inventory=current
            self.generation+=1
            self.last_error=None
            return current
        except BaseException:
            self.close()
            raise

    def notify(self):
        if self._running and self._pending is None:
            schedule=self._schedule or asyncio.get_running_loop().call_later
            self._pending=schedule(self._delay,self._refresh)

    def _refresh(self):
        self._pending=None
        if not self._running:
            return
        try:
            current=self._scan()
            if not isinstance(current,Inventory):
                raise ValueError("Invalid inventory")
            current=retain_modes(self.inventory,current)
            if current!=self.inventory:
                generation=self.generation+1
                self._on_change(current,generation)
                self.inventory=current
                self.generation=generation
            self.last_error=None
        except Exception:
            # Preserve last successful inventory. Do not log private metadata.
            self.last_error="registry_refresh_failed"

    def refresh_now(self):
        """An explicit confirmation may request a fresh structural inventory."""
        if not self._running:
            raise RuntimeError("Registry watcher not running")
        if self._pending is not None:
            self._pending.cancel()
            self._pending=None
        self._refresh()
        if self.last_error:
            raise RuntimeError("Registry refresh unresolved")
        return self.inventory

    def close(self):
        self._running=False
        if self._pending is not None:
            self._pending.cancel()
            self._pending=None
        unsubscribers,self._unsubscribers=self._unsubscribers,[]
        for unsubscribe in unsubscribers:
            try:
                unsubscribe()
            except Exception:
                self.last_error="registry_unsubscribe_failed"

def create_watcher(hass,on_change,*,delay=0.25):
    from homeassistant.core import callback
    from homeassistant.const import EVENT_STATE_CHANGED
    from homeassistant.helpers import entity_registry as er,device_registry as dr,area_registry as ar

    def subscribe(notify):
        @callback
        def changed(event):
            notify()
        @callback
        def state_filter(data):
            return structural_state_change(data)
        registered=[]
        try:
            for event in (er.EVENT_ENTITY_REGISTRY_UPDATED,dr.EVENT_DEVICE_REGISTRY_UPDATED,
                          ar.EVENT_AREA_REGISTRY_UPDATED):
                registered.append(hass.bus.async_listen(event,changed))
            registered.append(hass.bus.async_listen(EVENT_STATE_CHANGED,changed,event_filter=state_filter))
        except BaseException:
            for unsubscribe in registered:
                unsubscribe()
            raise
        return registered
    return RegistryWatcher(lambda:async_scan(hass),subscribe,on_change,delay=delay)
