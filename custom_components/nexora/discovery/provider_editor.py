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
from ..performance import phase

@dataclass(frozen=True,slots=True)
class EditorView:
    snapshot:BindingSnapshot
    inventory:object
    preview:object

@dataclass(frozen=True,slots=True)
class ImportIssue:
    code:str
    role:str=""
    entity_id:str=""

@dataclass(frozen=True,slots=True)
class ImportSkip:
    group:str
    issues:tuple

@dataclass(frozen=True,slots=True)
class ImportReport:
    imported:int
    preserved:int
    unresolved:int
    details:tuple=()

class BindingValidationError(ValueError):
    def __init__(self,issues):
        super().__init__("Missing, disabled or changed entity identity")
        self.issues=tuple(issues)

class ImportPreviewChanged(ValueError):
    """Require a new reviewed preview before any changed import."""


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
    issues=[]
    for r in binding.roles:
        out=[]
        for e in r.entities:
            # Check domain both before and after stable-id resolution.
            resolved=resolver.resolve(e)
            if resolved.status not in (ResolutionStatus.READY,ResolutionStatus.TEMPORARY):
                issues.append(ImportIssue("disabled_entity" if resolved.status==ResolutionStatus.DISABLED
                                          else "missing_entity",r.role,e.entity_id))
                continue
            if (e.registry_id is None and resolved.resolved.registry_id is not None
                    or e.entity_id.split(".")[0]!=resolved.resolved.entity_id.split(".")[0]):
                issues.append(ImportIssue("identity_changed",r.role,e.entity_id))
                continue
            out.append(resolved.resolved)
        refs[r.role]=tuple(out)
    if issues:
        raise BindingValidationError(issues)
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

def _legacy_candidates(preview):
    return tuple(b for b in preview.proposals if b.origin==BindingOrigin.LEGACY)

def _plan_import(current,inventory,candidates):
    """Pure plan used for both reviewed preview and final commit.

    No source calls, persistence, or state changes. Counts are per candidate
    (normally one per group); an ambiguous group may have multiple skips.
    """
    selected=list(current.bindings)
    existing={b.target for b in selected}
    eligible=[]
    preserved=0
    details=[]
    def skip(binding,*issues):
        details.append(ImportSkip(binding.target.id.removeprefix("native:"),tuple(issues)))
    counts={}
    for b in candidates:
        counts[b.target]=counts.get(b.target,0)+1
    for b in candidates:
        if b.target in existing:
            preserved+=1
            continue
        if counts[b.target]!=1:
            skip(b,ImportIssue("duplicate_candidate"))
            continue
        try:
            if not b.roles:
                # Preserve explicitly empty legacy family membership.
                if not cid_for(b).startswith("home.family."):
                    skip(b,ImportIssue("empty_binding"))
                    continue
                chosen=replace(proposal(cid_for(b),{},BindingOrigin.CONFIRMED),
                               disposition=BindingDisposition.EXCLUDED)
            else:
                chosen=validate(b,inventory,origin=BindingOrigin.CONFIRMED)
        except BindingValidationError as err:
            skip(b,*err.issues)
            continue
        except ValueError:
            skip(b,ImportIssue("invalid_mapping"))
            continue
        try:
            check_collisions((*selected,chosen),inventory)
        except ValueError:
            skip(b,ImportIssue("conflict_saved"))
            continue
        eligible.append(chosen)
    conflicts=set()
    for i,a in enumerate(eligible):
        for b in eligible[i+1:]:
            try:
                check_collisions((a,b),inventory)
            except ValueError:
                conflicts.update((a.target,b.target))
    imported=0
    for b in eligible:
        if b.target in conflicts:
            skip(b,ImportIssue("conflict_candidates"))
            continue
        selected.append(b)
        imported+=1
    return tuple(selected),ImportReport(imported,preserved,len(details),tuple(details))

def preview_import(view):
    """Evaluate all legacy candidates against the reviewed inventory."""
    return _plan_import(view.snapshot,view.inventory,_legacy_candidates(view.preview))[1]

def discovery_candidates(preview):
    """Only reviewed metadata/adapter proposals, never legacy or manual input."""
    return tuple(b for b in preview.proposals if b.roles and b.origin in
                 (BindingOrigin.METADATA,BindingOrigin.ADAPTER)
                 and b.disposition==BindingDisposition.CANDIDATE)

def plan_discovery(view):
    # Reuse strict identity, group uniqueness, existing decisions and
    # pairwise collision checks. No empty family exclusion is inferred.
    return _plan_import(view.snapshot,view.inventory,discovery_candidates(view.preview))

def import_details(report):
    """Local options-flow display: stable group, reason, role and entity ID.

    Do not include state values, private filesystem paths or raw exceptions.
    Reason codes are explained in the localized form.
    """
    lines=[]
    for detail in report.details:
        issues=[" ".join(filter(None,(i.code,i.role,i.entity_id))) for i in detail.issues]
        lines.append(detail.group+": "+"; ".join(issues))
    return "\n".join(lines) or "—"

# The old bundled cache names are fixed, but arbitrary user-created
# history bindings are not retired automatically.
RETIRED_HISTORY={
    "utility.e.j":("h.j","sensor.luxe_utility_electricity_jinghuafu"),
    "utility.e.l":("h.l","sensor.luxe_utility_electricity_lingshan"),
    "utility.g":("h.g","sensor.luxe_utility_gas_history"),
}

def plan_retire_history(snapshot,ready_roles):
    """Remove exactly the known retired cache roles, not their groups."""
    selected=[]
    removed=[]
    for b in snapshot.bindings:
        cid=b.target.id.removeprefix("native:")
        entry=RETIRED_HISTORY.get(cid)
        if entry and b.disposition==BindingDisposition.ACTIVE and entry[0] in ready_roles:
            if cid_for(b)!=cid:
                raise ValueError("Invalid retired history group")
            refs=b.entities_for("history")
            remaining=tuple(r for r in b.roles if r.role!="history")
            if remaining and len(refs)==1 and refs[0].entity_id==entry[1] and refs[0].attribute is None:
                removed.append((cid,entry[0],entry[1]))
                b=replace(b,roles=remaining)
        selected.append(b)
    return tuple(selected),tuple(removed)

class ProviderEditor:
    def __init__(self,storage,scan,sources,*,migration_sources=None):
        self.storage=storage
        self._scan=scan
        self._sources=sources
        self._migration_sources=migration_sources
        self._lock=asyncio.Lock()
        self._loaded=False
        self._profiles=None

    async def async_open(self,*,include_legacy=False):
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
            source=(self._migration_sources if include_legacy else None) or self._sources
            preview=await source(inventory)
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
            with phase('registry_scan'):
                inventory=self._scan()
            with phase('binding_projection'):
                profile=project(current,inventory,previous=self._profiles,history_config=history_config)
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

    async def async_confirm_discovery(self,view):
        """Atomic, explicit confirmation of a fresh, unchanged reviewed batch."""
        async with self._lock:
            current=self._current(view)
            original=discovery_candidates(view.preview)
            reviewed=plan_discovery(view)
            inventory=self._scan()
            fresh=await self._sources(inventory)
            if original!=discovery_candidates(fresh) or view.preview.issues!=fresh.issues:
                raise ImportPreviewChanged("Discovery preview changed")
            inventory=self._scan()
            planned=plan_discovery(EditorView(current,inventory,fresh))
            if planned!=reviewed:
                raise ImportPreviewChanged("Discovery validation changed")
            selected,report=planned
            await self._commit(current,selected,inventory)
            return report

    async def async_retire_history(self,view,ready_roles,reviewed):
        async with self._lock:
            current=self._current(view)
            selected,removed=plan_retire_history(current,ready_roles)
            if removed!=reviewed:
                raise ValueError("Retired history plan changed")
            return await self._commit(current,selected,self._scan())

    async def async_import(self,view):
        async with self._lock:
            current=self._current(view)
            original=_legacy_candidates(view.preview)
            reviewed=_plan_import(current,view.inventory,original)
            inventory=self._scan()
            source=self._migration_sources or self._sources
            fresh=await source(inventory)
            now=_legacy_candidates(fresh)
            if original!=now or view.preview.issues!=fresh.issues:
                raise ImportPreviewChanged("Legacy preview changed")
            # Parsing yielded to the event loop. Revalidate against the latest
            # inventory and reject any changed outcome or resolved identity.
            inventory=self._scan()
            planned=_plan_import(current,inventory,now)
            if planned!=reviewed:
                raise ImportPreviewChanged("Legacy import validation changed")
            selected,report=planned
            await self._commit(current,selected,inventory)
            return report

def get_editor(hass,entry_id):
    """One editor/store per config entry, shared by concurrent option flows."""
    from .scanner import async_scan
    from .storage import create_storage
    from .provider_roles import discover_configured_roles
    editors=hass.data.setdefault("nexora_provider_editors",{})
    if entry_id not in editors:
        async def sources(inventory):
            return await hass.async_add_executor_job(lambda:discover_configured_roles(inventory))

        async def migration_sources(inventory):
            from homeassistant.helpers import intent
            # Only an explicit migration preview reads the registered handlers.
            # No intent execution. Capture speech-only registered sources,
            # then perform static parsing off the HA event loop.
            raw={}
            try:
                from homeassistant.components.intent_script.helpers import ScriptIntentHandler
            except ImportError:
                return await hass.async_add_executor_job(lambda:discover_configured_roles(inventory))
            for h in intent.async_get(hass):
                if (type(h) is not ScriptIntentHandler or h.intent_type not in
                        ("LuxeLightQuery","LuxeApplianceQuery","LuxeUtilityQuery","LuxeHomeQuery")
                        or any(k in h.config for k in ("action","reprompt","card"))):
                    continue
                speech=h.config.get("speech")
                value=getattr(speech.get("text"),"template",None) if isinstance(speech,dict) else None
                if isinstance(value,str):
                    raw[h.intent_type]=value
            return await hass.async_add_executor_job(lambda:discover_configured_roles(inventory,legacy_sources=raw))
        editors[entry_id]=ProviderEditor(create_storage(hass,entry_id),lambda:async_scan(hass),sources,migration_sources=migration_sources)
    return editors[entry_id]
