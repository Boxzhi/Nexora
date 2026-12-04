"""Single-entry, revision-checked editor for provider roles.

Uses the existing private BindingStorage. No provider execution, services,
supplier requests or historical template reads. Discovery is explicitly
reviewed before any write.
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
    owner:object=None
    dynamic_openings:bool=False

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

def _plan_candidates(current,inventory,candidates):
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
                skip(b,ImportIssue("empty_binding"))
                continue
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

def discovery_candidates(preview):
    """Only reviewed metadata/adapter proposals, never legacy or manual input."""
    return tuple(b for b in preview.proposals if b.roles and b.origin in
                 (BindingOrigin.METADATA,BindingOrigin.ADAPTER)
                 and b.disposition==BindingDisposition.CANDIDATE)

def plan_discovery(view):
    # Reuse strict identity, group uniqueness, existing decisions and
    # pairwise collision checks. No empty family exclusion is inferred.
    return _plan_candidates(view.snapshot,view.inventory,discovery_candidates(view.preview))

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

class ProviderEditor:
    def __init__(self,storage,scan,sources,*,dynamic_openings=False):
        self.storage=storage
        self._scan=scan
        self._sources=sources
        self._lock=asyncio.Lock()
        self._loaded=False
        self.dynamic_openings=dynamic_openings
        self._profiles=None
        self._owner=object()
        self._closed=False

    def _require_open(self):
        if self._closed:
            raise RuntimeError("Binding editor closed")

    async def async_close(self):
        # Reject new work immediately, then serialize with a write that
        # was already admitted. Never delete or rewrite saved bindings.
        self._closed=True
        async with self._lock:
            self._profiles=None

    async def _load(self):
        from .openings import commit_opening_migration
        if not self._loaded:
            await self.storage.async_load()
            if self.dynamic_openings:
                await commit_opening_migration(self.storage,expected_revision=self.storage.snapshot.revision)
            self._loaded=True

    def _review_preview(self,snapshot,preview):
        if not self.dynamic_openings:
            return preview
        from .openings import legacy_opening_group
        retained={b.target.id for b in snapshot.bindings}
        return replace(preview,proposals=tuple(b for b in preview.proposals
            if not legacy_opening_group(b.target.id.removeprefix("native:")) or b.target.id in retained))

    async def async_open(self):
        async with self._lock:
            self._require_open()
            await self._load()
            try:
                saved=self.storage.snapshot
            except RuntimeError:
                # Reopening after ambiguous I/O is an explicit reload.
                saved=await self.storage.async_load()
            inventory=self._scan()
            preview=self._review_preview(saved,await self._sources(inventory))
            self._require_open()
            return EditorView(saved,inventory,preview,self._owner,self.dynamic_openings)

    async def async_profiles(self,*,history_config=None):
        """Refresh independent projections from the same confirmed storage.

        Does not scan legacy templates or write on discovery. A failed or
        ambiguous save must be reopened explicitly before another projection.
        """
        from .provider_profiles import project
        async with self._lock:
            self._require_open()
            await self._load()
            self._require_open()
            current=self.storage.snapshot
            with phase('registry_scan'):
                inventory=self._scan()
            with phase('binding_projection'):
                profile=project(current,inventory,previous=self._profiles,history_config=history_config,
                                dynamic_openings=self.dynamic_openings)
            self._profiles=profile
            return profile

    def _current(self,view):
        self._require_open()
        if not isinstance(view,EditorView) or view.owner is not self._owner:
            raise ValueError("Stale binding editor")
        current=self.storage.snapshot
        if view.snapshot!=current:
            raise ValueError("Stale binding revision")
        return current

    async def _commit(self,current,bindings,inventory):
        self._require_open()
        from .openings import plan_opening_migration
        check_collisions(bindings,inventory)
        if self.dynamic_openings:
            bindings=plan_opening_migration(BindingSnapshot(current.revision,tuple(bindings))).bindings
        if tuple(bindings)==current.bindings:
            return current
        return await self.storage.async_commit(BindingSnapshot(current.revision+1,tuple(bindings)),
                                               expected_revision=current.revision)

    async def async_save(self,view,binding):
        async with self._lock:
            current=self._current(view)
            inventory=self._scan()
            from .openings import legacy_opening_group
            if self.dynamic_openings and legacy_opening_group(cid_for(binding)) and current.get(binding.target) is None:
                raise ValueError("Use opening management for new bindings")
            # Non-manual confirmation must be from the displayed preview.
            if binding.origin!=BindingOrigin.MANUAL and binding not in discovery_candidates(view.preview):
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

    async def async_save_opening(self,view,kind,entity_id,*,previous=None,name=None,
                                 semantics=None,include_overview=True,include_safety=False,
                                 manual=False):
        from .openings import (opening_choices,selectable_openings,opening_binding,
                               validate_opening_binding,legacy_opening_refs,retained_opening_refs)
        async with self._lock:
            current=self._current(view)
            inventory=self._scan()
            saved,candidates=opening_choices(current,view.inventory,kind,manual=manual)
            old=saved.get(previous) if previous is not None else None
            if previous is not None and (old is None or old.disposition!=BindingDisposition.ACTIVE):
                raise ValueError("Unknown active opening")
            retained=retained_opening_refs(old,kind)
            reviewed={c.ref.entity_id:c for c in selectable_openings(view.inventory,kind,manual=manual,retained=retained)
                      if c.target.id in candidates or old and c.target==old.target}
            choice=reviewed.get(entity_id)
            if choice is None or choice.ref.identity in legacy_opening_refs(current):
                raise ValueError("Unreviewed opening")
            _,fresh_candidates=opening_choices(current,inventory,kind,manual=manual)
            fresh=next((c for c in selectable_openings(inventory,kind,manual=manual,retained=retained)
                        if c.target==choice.target and c.ref==choice.ref
                        and (c.target.id in fresh_candidates or old and c.target==old.target)),None)
            if fresh is None:
                raise ImportPreviewChanged("Opening identity changed")
            chosen=opening_binding(fresh,name=name,semantics=semantics,
                                   origin=BindingOrigin.MANUAL if manual else BindingOrigin.CONFIRMED,
                                   include_overview=include_overview,include_safety=include_safety)
            # Editing a migrated lid may not silently discard its verified
            # event strategy; changing its primary entity is a separate decision.
            if old and dict(old.options).get("event_strategy"):
                if chosen.target!=old.target or dict(chosen.options).get("purpose")!="lid":
                    raise ValueError("Legacy lid event requires explicit future reassignment")
                opts=dict(chosen.options)
                opts.update((k,v) for k,v in old.options if k in ("legacy_target","event_strategy"))
                chosen=validate_opening_binding(replace(chosen,options=tuple(opts.items()),
                        roles=chosen.roles+tuple(r for r in old.roles if r.role=="lid_event")))
            elif old and dict(old.options).get("legacy_target"):
                chosen=validate_opening_binding(replace(chosen,options=chosen.options+(
                    ("legacy_target",dict(old.options)["legacy_target"]),)))
            if any(b.target==chosen.target and (old is None or b.target!=old.target)
                   for b in current.bindings):
                raise ValueError("Opening already configured or excluded")
            rows=[chosen if old and b.target==old.target else b for b in current.bindings]
            if old is None:
                rows.append(chosen)
            return await self._commit(current,rows,inventory)

    async def async_opening_decision(self,view,kind,target_id,action):
        from .openings import opening_choices,opening_binding,ContactSemantics,OpeningPurpose,validate_opening_binding
        async with self._lock:
            current=self._current(view)
            inventory=self._scan()
            saved,candidates=opening_choices(current,view.inventory,kind,manual=True)
            old=saved.get(target_id)
            if action=="restore":
                if old is None or old.disposition!=BindingDisposition.EXCLUDED:
                    raise ValueError("Unknown exclusion")
                if dict(old.options).get("event_strategy")=="legacy_lid":
                    # Restore the explicitly retained pair, rather than losing
                    # the dedicated event source on a generic clear decision.
                    from ..core.bindings import RoleBinding
                    chosen=validate_opening_binding(replace(old,
                        disposition=BindingDisposition.ACTIVE,excluded_refs=(),
                        roles=(RoleBinding("contact",(old.excluded_refs[0],)),
                               RoleBinding("lid_event",(old.excluded_refs[1],)))))
                    rows=[chosen if b.target==old.target else b for b in current.bindings]
                else:
                    rows=[b for b in current.bindings if b.target!=old.target]
            elif action=="exclude":
                if old is None:
                    c=candidates.get(target_id)
                    if c is None:
                        raise ValueError("Unknown candidate")
                    fresh_saved,fresh_candidates=opening_choices(current,inventory,kind,manual=True)
                    fresh=fresh_candidates.get(target_id)
                    if fresh is None or fresh.ref!=c.ref:
                        raise ImportPreviewChanged("Opening identity changed")
                    # Excluding an unclassified contact does not assign it a
                    # real purpose; the non-executable tombstone uses a generic
                    # custom category solely to satisfy the storage contract.
                    semantics=ContactSemantics(OpeningPurpose.CUSTOM,custom_purpose="unassigned") if kind.value=="contact" else None
                    old=opening_binding(fresh,semantics=semantics,origin=BindingOrigin.MANUAL)
                if old.disposition!=BindingDisposition.ACTIVE:
                    raise ValueError("Opening is not active")
                role="cover" if kind.value=="curtain" else "contact"
                chosen=validate_opening_binding(replace(old,roles=(),disposition=BindingDisposition.EXCLUDED,
                            excluded_refs=old.entities_for(role)+old.entities_for("lid_event")))
                rows=[b for b in current.bindings if b.target!=old.target]+[chosen]
            else:
                raise ValueError("Unknown opening action")
            return await self._commit(current,rows,inventory)

    async def async_confirm_discovery(self,view):
        """Atomic, explicit confirmation of a fresh, unchanged reviewed batch."""
        async with self._lock:
            current=self._current(view)
            original=discovery_candidates(view.preview)
            reviewed=plan_discovery(view)
            inventory=self._scan()
            fresh=self._review_preview(current,await self._sources(inventory))
            self._require_open()
            if original!=discovery_candidates(fresh) or view.preview.issues!=fresh.issues:
                raise ImportPreviewChanged("Discovery preview changed")
            inventory=self._scan()
            planned=plan_discovery(EditorView(current,inventory,fresh))
            if planned!=reviewed:
                raise ImportPreviewChanged("Discovery validation changed")
            selected,report=planned
            await self._commit(current,selected,inventory)
            return report

def get_editor(hass,entry_id):
    """One editor/store per existing config entry, shared by option flows."""
    entry=hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain!="nexora":
        raise ValueError("Nexora config entry no longer exists")
    from .scanner import async_scan
    from .storage import create_storage
    from .provider_roles import discover_configured_roles
    editors=hass.data.setdefault("nexora_provider_editors",{})
    if entry_id not in editors:
        async def sources(inventory):
            return await hass.async_add_executor_job(lambda:discover_configured_roles(inventory))

        editors[entry_id]=ProviderEditor(create_storage(hass,entry_id),lambda:async_scan(hass),sources,dynamic_openings=True)
    return editors[entry_id]


async def async_release_editor(hass,entry_id):
    """Retire one editor generation; retain its private storage on disk."""
    editors=getattr(hass,"data",{}).get("nexora_provider_editors",{})
    editor=editors.get(entry_id)
    if editor is not None:
        await editor.async_close()
        if editors.get(entry_id) is editor:
            editors.pop(entry_id)
