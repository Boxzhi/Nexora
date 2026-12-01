"""Single-entry, revision-checked editor for provider roles.

Uses the existing private BindingStorage. No provider execution, services,
supplier requests or writes to legacy YAML. An explicit import is a batch
of independently reviewed legacy groups, never an automatic rescan write.
"""
import asyncio
from dataclasses import dataclass,replace
from ..core.bindings import BindingSnapshot,BindingDisposition,BindingOrigin,DeviceBinding
from .provider_roles import GROUPS,LIGHT_ROOMS,SCOPES,proposal,discover_provider_roles
from .resolver import IdentityResolver,ResolutionStatus

@dataclass(frozen=True,slots=True)
class EditorView:
    snapshot:BindingSnapshot
    inventory:object
    preview:object

@dataclass(frozen=True,slots=True)
class ImportReport:
    imported:int
    preserved:int
    unresolved:int

def cid_for(binding):
    cid=binding.target.id.removeprefix("native:")
    spec=GROUPS.get(cid)
    if (spec is None or binding.target!=spec.target or binding.kind!="provider."+cid
            or binding.adapter_id!="native.role"):
        raise ValueError("Invalid provider group identity")
    return cid

def options_for(cid,raw,roles):
    """Only known semantic options are accepted; no raw executable config."""
    if not isinstance(raw,dict):
        raise ValueError("Invalid options")
    expected={}
    if cid.startswith(("lights.","home.light.")):
        key=cid.split(".")[-1]
        expected={"scope":SCOPES[LIGHT_ROOMS[key]]}
    elif cid.startswith("home.family."):
        expected={"presence_policy":"wifi_any"}
    elif cid.startswith("home.presence."):
        kind=raw.get("sensor_kind")
        if kind not in ("es3","es5","radar"):
            raise ValueError("Sensor semantics must be specified")
        expected={"sensor_kind":kind}
    elif cid=="home.lid":
        expected={"invert_contact":True}
    elif cid=="home.utility":
        for role in ("e1","e2"):
            label=raw.get(role+"_label")
            if role in roles or label is not None:
                if (type(label) is not str or not label.endswith("电费") or len(label)>48
                        or label in ("燃气费","水费") or any(c in label for c in "\r\n；：")):
                    raise ValueError("Invalid account label")
                expected[role+"_label"]=label
        if len(set(expected.values()))!=len(expected):
            raise ValueError("Duplicate account label")
    if set(raw)-set(expected) or any(k in raw and (type(raw[k]) is not type(v) or raw[k]!=v) for k,v in expected.items()):
        raise ValueError("Invalid semantic option")
    return tuple(sorted(expected.items()))

def validate(binding,inventory,*,origin):
    cid=cid_for(binding)
    if binding.disposition==BindingDisposition.EXCLUDED:
        raise ValueError("Excluded proposal")
    if not binding.roles:
        raise ValueError("Empty selection; use explicit exclusion")
    resolver=IdentityResolver(inventory)
    refs={}
    for r in binding.roles:
        out=[]
        for e in r.entities:
            # Check domain both before and after stable-id resolution.
            resolved=resolver.resolve(e)
            if resolved.status not in (ResolutionStatus.READY,ResolutionStatus.TEMPORARY):
                raise ValueError("Missing or disabled entity")
            if (e.registry_id is None and resolved.resolved.registry_id is not None
                    or e.entity_id.split(".")[0]!=resolved.resolved.entity_id.split(".")[0]):
                raise ValueError("Entity domain changed")
            out.append(resolved.resolved)
        refs[r.role]=tuple(out)
    if len(refs.get("tracker",()))>32:
        raise ValueError("Too many trackers")
    opts=options_for(cid,dict(binding.options),refs)
    return replace(proposal(cid,refs,origin,name=binding.name,options=opts),
                   disposition=BindingDisposition.ACTIVE)

def check_collisions(bindings,inventory=None):
    """No duplicate sources in an aggregate; cross-module sharing allowed."""
    claimed={}
    resolver=IdentityResolver(inventory) if inventory is not None else None
    for b in bindings:
        if b.disposition!=BindingDisposition.ACTIVE or not b.target.id.startswith("native:"):
            continue
        cid=cid_for(b)
        for r in b.roles:
            if cid.startswith("home.family."):key="family"
            elif cid.startswith("lights."):key="lights"
            elif cid.startswith("home.light."):key="home_lights"
            elif cid.startswith("home.environment."):key="environment:"+r.role
            elif cid.startswith("home.curtain."):key="curtain"
            elif cid.startswith("home.water."):key="water"
            elif cid.startswith("home.battery."):key="battery"
            elif cid.startswith("utility.") and r.role in ("balance","history"):key="utility:"+r.role
            elif cid=="home.utility":key="home_utility"
            elif cid=="home.gasdebt":key="home_utility"
            elif cid=="home.lid":key="contact"
            else:continue
            for ref in r.entities:
                current=resolver.resolve(ref).resolved if resolver else None
                identity=(current or ref).identity
                token=(key,identity)
                owner=(cid,r.role)
                if token in claimed and claimed[token]!=owner:
                    raise ValueError("Duplicate provider source")
                claimed[token]=owner

def manual_proposal(view,cid,selections,*,name=None,options=None):
    """Resolve selections against the inventory displayed to the user."""
    if not isinstance(selections,dict):
        raise ValueError("Invalid selection")
    by_entity={e.ref.entity_id:e for e in view.inventory.entities}
    refs={}
    for role,ids in selections.items():
        if type(ids) not in (list,tuple) or len(ids)>32 or len(set(ids))!=len(ids):
            raise ValueError("Invalid entity selection")
        chosen=[]
        for eid in ids:
            e=by_entity.get(eid)
            if e is None or e.disabled:
                raise ValueError("Selected entity not in reviewed inventory")
            chosen.append(e.ref)
        refs[role]=tuple(chosen)
    opts=options_for(cid,options or {},{k:v for k,v in refs.items() if v})
    return proposal(cid,refs,BindingOrigin.MANUAL,name=name,options=opts)

class ProviderEditor:
    def __init__(self,storage,scan,sources):
        self.storage=storage
        self._scan=scan
        self._sources=sources
        self._lock=asyncio.Lock()
        self._loaded=False
        self._profiles=None

    async def async_open(self):
        async with self._lock:
            if not self._loaded:
                await self.storage.async_load()
                self._loaded=True
            try:
                saved=self.storage.snapshot
            except RuntimeError:
                # Reopening after ambiguous I/O is an explicit reload.
                saved=await self.storage.async_load()
            inventory=self._scan()
            preview=await self._sources(inventory)
            return EditorView(saved,inventory,preview)

    async def async_profiles(self,*,history_config=None):
        """Refresh independent projections from the same confirmed storage.

        Does not scan legacy templates or write on discovery. A failed or
        ambiguous save must be reopened explicitly before another projection.
        """
        from .provider_profiles import project
        async with self._lock:
            if not self._loaded:
                await self.storage.async_load()
                self._loaded=True
            current=self.storage.snapshot
            profile=project(current,self._scan(),previous=self._profiles,history_config=history_config)
            self._profiles=profile
            return profile

    def _current(self,view):
        current=self.storage.snapshot
        if not isinstance(view,EditorView) or view.snapshot!=current:
            raise ValueError("Stale binding revision")
        return current

    async def _commit(self,current,bindings,inventory):
        check_collisions(bindings,inventory)
        if tuple(bindings)==current.bindings:
            return current
        return await self.storage.async_commit(BindingSnapshot(current.revision+1,tuple(bindings)),
                                               expected_revision=current.revision)

    async def async_save(self,view,binding):
        async with self._lock:
            current=self._current(view)
            inventory=self._scan()
            # Non-manual confirmation must be from the displayed preview.
            if binding.origin!=BindingOrigin.MANUAL and binding not in view.preview.proposals:
                raise ValueError("Unknown candidate")
            # A manual proposal must also refer to a reviewed identity. No
            # supplied unregistered reference may bypass the displayed scan.
            reviewed={e.ref.identity:e.ref for e in view.inventory.entities}
            for r in binding.roles:
                for e in r.entities:
                    if reviewed.get(e.identity)!=e:
                        raise ValueError("Unreviewed reference")
            chosen=validate(binding,inventory,origin=BindingOrigin.MANUAL if binding.origin==BindingOrigin.MANUAL else BindingOrigin.CONFIRMED)
            return await self._commit(current,[b for b in current.bindings if b.target!=chosen.target]+[chosen],inventory)

    async def async_exclude(self,view,cid):
        async with self._lock:
            current=self._current(view)
            target=GROUPS[cid].target
            # Group-specific exclusion, not a global ban on the same entity
            # used intentionally by another provider.
            chosen=replace(proposal(cid,{},BindingOrigin.MANUAL),disposition=BindingDisposition.EXCLUDED)
            return await self._commit(current,[b for b in current.bindings if b.target!=target]+[chosen],self._scan())

    async def async_clear(self,view,cid):
        async with self._lock:
            current=self._current(view)
            target=GROUPS[cid].target
            return await self._commit(current,[b for b in current.bindings if b.target!=target],self._scan())

    async def async_import(self,view):
        async with self._lock:
            current=self._current(view)
            inventory=self._scan()
            fresh=await self._sources(inventory)
            # Reject a changed source or entity identity between preview and
            # confirmation; do not import a new mapping the user has not seen.
            original=tuple(b for b in view.preview.proposals if b.origin==BindingOrigin.LEGACY)
            now=tuple(b for b in fresh.proposals if b.origin==BindingOrigin.LEGACY)
            if original!=now or view.preview.issues!=fresh.issues:
                raise ValueError("Legacy preview changed")
            # Static source parsing yielded to the event loop. Validate all
            # selected identities again against the latest registry snapshot.
            inventory=self._scan()
            selected=list(current.bindings)
            existing={b.target for b in selected}
            eligible=[]
            imported=preserved=unresolved=0
            seen=set()
            for b in now:
                if b.target in existing:
                    preserved+=1
                    continue
                if b.target in seen or sum(x.target==b.target for x in now)!=1:
                    unresolved+=1
                    continue
                seen.add(b.target)
                try:
                    if not b.roles:
                        # Only explicitly empty legacy family membership is
                        # meaningful, not an incomplete vendor device schema.
                        if not cid_for(b).startswith("home.family."):
                            raise ValueError("Empty legacy binding")
                        chosen=replace(proposal(cid_for(b),{},BindingOrigin.CONFIRMED),
                                       disposition=BindingDisposition.EXCLUDED)
                    else:
                        chosen=validate(b,inventory,origin=BindingOrigin.CONFIRMED)
                    check_collisions((*selected,chosen),inventory)
                except ValueError:
                    unresolved+=1
                    continue
                eligible.append(chosen)
            # Two new conflicting legacy groups must not depend on import
            # ordering. Skip both rather than arbitrarily choosing the first.
            conflicts=set()
            for i,a in enumerate(eligible):
                for b in eligible[i+1:]:
                    try:
                        check_collisions((a,b),inventory)
                    except ValueError:
                        conflicts.update((a.target,b.target))
            for b in eligible:
                if b.target in conflicts:
                    unresolved+=1
                    continue
                selected.append(b)
                imported+=1
            await self._commit(current,selected,inventory)
            return ImportReport(imported,preserved,unresolved)

def get_editor(hass,entry_id):
    """One editor/store per config entry, shared by concurrent option flows."""
    from .scanner import async_scan
    from .storage import create_storage
    from homeassistant.helpers import intent
    editors=hass.data.setdefault("nexora_provider_editors",{})
    if entry_id not in editors:
        async def sources(inventory):
            # No intent execution. Capture speech-only registered sources,
            # then perform static parsing off the HA event loop.
            raw={}
            try:
                from homeassistant.components.intent_script.helpers import ScriptIntentHandler
            except ImportError:
                return await hass.async_add_executor_job(lambda:discover_provider_roles(inventory))
            for h in intent.async_get(hass):
                if (type(h) is not ScriptIntentHandler or h.intent_type not in
                        ("LuxeLightQuery","LuxeApplianceQuery","LuxeUtilityQuery","LuxeHomeQuery")
                        or any(k in h.config for k in ("action","reprompt","card"))):
                    continue
                speech=h.config.get("speech")
                value=getattr(speech.get("text"),"template",None) if isinstance(speech,dict) else None
                if isinstance(value,str):
                    raw[h.intent_type]=value
            return await hass.async_add_executor_job(lambda:discover_provider_roles(inventory,legacy_sources=raw))
        editors[entry_id]=ProviderEditor(create_storage(hass,entry_id),lambda:async_scan(hass),sources)
    return editors[entry_id]
