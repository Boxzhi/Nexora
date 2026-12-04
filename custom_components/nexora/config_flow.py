"""Configure a fallback agent and local account labels."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import conversation
from .runtime_mode import native_options,effective_settings,BASIC_KEYS

DEFAULT_AGENT="conversation.home_assistant"

def _agent(hass,aid):
    if not isinstance(aid,str) or not aid:
        return None
    try:
        return conversation.async_get_agent(hass,aid)
    except (ValueError,KeyError,TypeError):
        return None

def _agent_choices(hass,selected,*,exclude=None):
    """Same loaded entity and legacy agent families as HA's agent/list."""
    names={}
    component=hass.data.get(conversation.DATA_COMPONENT)
    for entity in component.entities if component is not None else ():
        state=hass.states.get(entity.entity_id)
        names[entity.entity_id]=state.name if state is not None else (entity.name or entity.entity_id)
    manager=conversation.get_agent_manager(hass)
    for info in manager.async_get_agent_info():
        names.setdefault(info.id,info.name)
    names.setdefault(DEFAULT_AGENT,"Home Assistant")
    names={aid:str(name or aid) for aid,name in names.items()
           if aid!=exclude and _agent(hass,aid) is not None}
    # A temporarily unavailable existing selection remains visible; it is
    # never silently substituted. Only an unchanged stored ID may be kept.
    if selected and selected!=exclude and selected not in names:
        chinese=getattr(hass.config,"language","").startswith("zh")
        names[selected]=selected+("（当前不可用）" if chinese else " (currently unavailable)")
    counts={}
    for name in names.values():
        counts[name]=counts.get(name,0)+1
    return {aid:(name if counts[name]==1 else f"{name} · {aid}")
            for aid,name in sorted(names.items(),key=lambda row:(row[1].casefold(),row[0]))}

class ConfigFlow(config_entries.ConfigFlow, domain="nexora"):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        return NexoraOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")
        defaults={"fallback_agent":"conversation.home_assistant","primary_label":"主账户",
                  "secondary_label":"第二账户","secondary":""}
        if user_input is not None:
            values={key:user_input.get(key,defaults[key]) for key in BASIC_KEYS}
            if any(type(v) is not str for v in values.values()):
                errors["base"]="invalid_label"
            else:
                data={key:v.strip() for key,v in values.items()}
                agent=_agent(self.hass,data["fallback_agent"])
                if agent is None:
                    errors["fallback_agent"]="invalid_agent"
                elif not data["primary_label"] or any(len(data[key])>40 for key in BASIC_KEYS[1:]):
                    errors["base"]="invalid_label"
                else:
                    return self.async_create_entry(title="Nexora",data=data)
            defaults.update({key:v for key,v in values.items() if type(v) is str})
        choices=_agent_choices(self.hass,DEFAULT_AGENT)
        if defaults["fallback_agent"] not in choices:
            defaults["fallback_agent"]=DEFAULT_AGENT if DEFAULT_AGENT in choices else next(iter(choices),DEFAULT_AGENT)
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("fallback_agent", default=defaults["fallback_agent"]):vol.In(choices),
            vol.Required("primary_label", default=defaults.get("primary_label", "主账户")): str,
            vol.Optional("secondary_label", default=defaults.get("secondary_label", "第二账户")): str,
            vol.Optional("secondary", default=defaults.get("secondary", "")): str,
        }), errors=errors)

class NexoraOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self,user_input=None):
        return self.async_show_menu(step_id="init",menu_options=["basic","bindings","history","runtime_diagnostics"])

    async def async_step_runtime_diagnostics(self,user_input=None):
        if user_input is not None:
            return self.async_abort(reason="diagnostics_finished")
        from .performance import format_performance
        from .binding_labels import chinese
        zh=chinese(self.hass)
        agent=_agent(self.hass,self.config_entry.entry_id)
        if not callable(getattr(agent,"performance_snapshot",None)):
            return self.async_abort(reason="diagnostics_unavailable")
        report=format_performance(agent.performance_snapshot(),zh)
        return self.async_show_form(step_id="runtime_diagnostics",data_schema=vol.Schema({}),
            description_placeholders={"report":report})

    async def async_step_bindings(self,user_input=None):
        try:
            self._binding_view=await self._binding_editor().async_open()
        except (ValueError,TypeError,RuntimeError,OSError):
            return self.async_abort(reason="binding_unavailable")
        return self.async_show_menu(step_id="bindings",menu_options=[
            "binding_utility","binding_lights","binding_appliance","binding_home","binding_review_start"])

    async def _binding_category_step(self,category):
        if not hasattr(self,"_binding_view"):
            return self.async_abort(reason="binding_unavailable")
        self._binding_category=category
        return await self.async_step_binding_action()

    async def async_step_binding_utility(self,user_input=None):
        return await self._binding_category_step("utility")

    async def async_step_binding_lights(self,user_input=None):
        return await self._binding_category_step("lights")

    async def async_step_binding_appliance(self,user_input=None):
        return await self._binding_category_step("appliance")

    async def async_step_binding_home(self,user_input=None):
        return await self._binding_category_step("home")

    async def async_step_binding_review_start(self,user_input=None):
        try:
            self._binding_view=await self._binding_editor().async_open()
        except (ValueError,TypeError,RuntimeError,OSError):
            return self.async_abort(reason="binding_unavailable")
        return await self.async_step_binding_review()

    async def async_step_history(self,user_input=None):
        try:
            self._binding_view=await self._binding_editor().async_open()
        except (ValueError,TypeError,RuntimeError,OSError):
            return self.async_abort(reason="binding_unavailable")
        self._history_base=dict(self.config_entry.options)
        self._history_settings=effective_settings(self.config_entry)
        self._history_discovered=await self._history_candidates()
        return await self.async_step_history_config()

    async def async_step_basic(self,user_input=None):
        defaults={"fallback_agent":"conversation.home_assistant","primary_label":"主账户",
                  "secondary_label":"第二账户","secondary":""}
        settings=effective_settings(self.config_entry)
        if user_input is None:
            self._basic_base=dict(self.config_entry.options)
            self._basic_settings=settings
        errors={}
        if user_input is not None:
            try:
                if any(type(user_input.get(k,"")) is not str for k in BASIC_KEYS):
                    raise ValueError("Invalid basic settings")
                data={k:user_input.get(k,"").strip() for k in BASIC_KEYS}
            except (KeyError,ValueError,TypeError):
                data=None
            if data is None:
                errors["base"]="invalid_label"
            elif (not data["fallback_agent"] or data["fallback_agent"]==self.config_entry.entry_id
                  or (_agent(self.hass,data["fallback_agent"]) is None and
                      data["fallback_agent"]!=settings.get("fallback_agent"))):
                errors["fallback_agent"]="invalid_agent"
            elif not data["primary_label"] or any(len(data[k])>40 for k in BASIC_KEYS[1:]):
                errors["base"]="invalid_label"
            elif (dict(self.config_entry.options)!=self._basic_base or settings!=self._basic_settings):
                errors["base"]="settings_changed"
            elif data=={k:self._basic_settings.get(k,defaults[k]) for k in BASIC_KEYS}:
                return self.async_abort(reason="basic_unchanged")
            else:
                return self.async_create_entry(title="",data=native_options({**self._basic_base,**data}))
        values={k:settings.get(k,defaults[k]) for k in BASIC_KEYS}
        if user_input is not None:
            values.update({k:user_input[k] for k in BASIC_KEYS if type(user_input.get(k)) is str
                           and (k!="fallback_agent" or user_input[k]!=self.config_entry.entry_id)})
        stored=settings.get("fallback_agent",DEFAULT_AGENT)
        choices=_agent_choices(self.hass,stored,exclude=self.config_entry.entry_id)
        if values["fallback_agent"] not in choices:
            # Preserve a valid stored selection after rejected input.
            # Never offer arbitrary submitted IDs or the current agent.
            values["fallback_agent"]=(stored if stored in choices else
                                      DEFAULT_AGENT if DEFAULT_AGENT in choices else next(iter(choices),DEFAULT_AGENT))
        return self.async_show_form(step_id="basic",data_schema=vol.Schema({
            (vol.Optional if k=="secondary" else vol.Required)(k,default=values[k]):
                vol.In(choices) if k=="fallback_agent" else str for k in BASIC_KEYS
        }),errors=errors)

    def _binding_editor(self):
        from .discovery.provider_editor import get_editor
        return get_editor(self.hass,self.config_entry.entry_id)

    def _binding_done(self):
        options=dict(self.config_entry.options)
        return self.async_create_entry(title="",data=native_options(options))

    def _entity_selector(self,domains,multiple):
        from homeassistant.helpers import selector
        return selector.EntitySelector(selector.EntitySelectorConfig(domain=domains,multiple=multiple))

    async def async_step_binding_action(self,user_input=None):
        from .binding_labels import ACTIONS,chinese,localized,group_choices
        if not hasattr(self,"_binding_category"):
            return self.async_abort(reason="binding_unavailable")
        zh=chinese(self.hass)
        choices=group_choices(self._binding_view,self._binding_category,zh)
        if self._binding_category=="home":
            choices.update({"opening_manager_curtain":"窗帘设备管理" if zh else "Curtain management",
                            "opening_manager_contact":"开合传感器管理" if zh else "Contact sensor management"})
        errors={}
        if user_input is not None:
            action=user_input.get("action")
            cid=user_input.get("group")
            if action in ACTIONS and cid in choices:
                from .discovery.openings import MANAGERS
                if cid in MANAGERS:
                    self._opening_kind=MANAGERS[cid]
                    self._opening_action=action
                    return await self.async_step_opening_select()
                self._binding_group=cid
                self._binding_action=action
                if action=="edit":
                    return await self.async_step_binding_edit()
                if action=="candidate":
                    return await self.async_step_binding_candidate()
                return await self.async_step_binding_decision()
            errors["base"]="binding_invalid"
        return self.async_show_form(step_id="binding_action",data_schema=vol.Schema({
            vol.Required("group"):vol.In(choices),
            vol.Required("action",default="edit"):vol.In({k:localized(v,zh) for k,v in ACTIONS.items()}),
        }),errors=errors)

    async def async_step_opening_select(self,user_input=None):
        from .discovery.openings import opening_choices
        from .core.bindings import BindingDisposition
        from .binding_labels import chinese
        if getattr(self,"_binding_category",None)!="home" or not hasattr(self,"_opening_kind"):
            return self.async_abort(reason="binding_unavailable")
        zh=chinese(self.hass)
        action=self._opening_action
        saved,candidates=opening_choices(self._binding_view.snapshot,self._binding_view.inventory,
                                         self._opening_kind,manual=action!="candidate")
        choices={}
        for key,b in saved.items():
            excluded=b.disposition==BindingDisposition.EXCLUDED
            if action=="restore" and excluded or action in ("edit","exclude") and not excluded:
                refs=b.excluded_refs if excluded else b.roles[0].entities
                choices[key]=b.name+" · "+refs[0].entity_id+("（已排除）" if excluded and zh else " (Excluded)" if excluded else "（已绑定）" if zh else " (Bound)")
        if action in ("edit","candidate","exclude"):
            choices.update({key:c.name+" · "+c.ref.entity_id for key,c in candidates.items()})
        if not choices:
            return self.async_abort(reason="binding_no_candidates")
        errors={}
        if user_input is not None:
            key=user_input.get("opening")
            if type(key) is str and key in choices:
                self._opening_selected=key
                if action in ("exclude","restore"):
                    return await self.async_step_opening_decision()
                return await self.async_step_opening_edit()
            errors["base"]="binding_invalid"
        return self.async_show_form(step_id="opening_select",data_schema=vol.Schema({
            vol.Required("opening"):vol.In(choices)}),errors=errors)

    async def async_step_opening_edit(self,user_input=None):
        from .discovery.openings import opening_choices,selectable_openings,ContactSemantics,OpeningPurpose,retained_opening_refs
        from .binding_labels import chinese
        from .core.bindings import BindingDisposition
        from .discovery.resolver import IdentityResolver
        kind=self._opening_kind
        manual=self._opening_action=="edit"
        if self._opening_action not in ("edit","candidate"):
            return self.async_abort(reason="binding_unavailable")
        view=self._binding_view
        saved,candidates=opening_choices(view.snapshot,view.inventory,kind,manual=manual)
        old=saved.get(self._opening_selected)
        candidate=candidates.get(self._opening_selected)
        if old is None and candidate is None or old and old.disposition!=BindingDisposition.ACTIVE:
            return self.async_abort(reason="binding_unavailable")
        opts=dict(old.options) if old else {}
        role="cover" if kind.value=="curtain" else "contact"
        current=IdentityResolver(view.inventory).resolve(old.entities_for(role)[0]).resolved if old else candidate.ref
        selectable={c.ref.entity_id:c.name+" · "+c.ref.entity_id
                    for c in selectable_openings(view.inventory,kind,manual=manual,retained=retained_opening_refs(old,kind))
                    if c.target.id in candidates or old and c.target==old.target}
        if not selectable:
            return self.async_abort(reason="binding_no_candidates")
        name=old.name if old else candidate.name
        default=current.entity_id if current and current.entity_id in selectable else None
        # Never preselect an unrelated entity when the saved identity is missing.
        entity_field=vol.Required("entity",default=default) if default is not None else vol.Required("entity")
        fields={entity_field:vol.In(selectable),
                vol.Required("name",default=name):str,
                vol.Required("include_overview",default=opts.get("include_overview",True)):bool}
        contact=kind.value=="contact"
        if contact:
            zh=chinese(self.hass)
            purposes=dict(zip((p.value for p in OpeningPurpose),
                ("窗户","门","马桶盖","柜门","抽屉","车库门","自定义用途") if zh else
                ("Window","Door","Toilet lid","Cabinet","Drawer","Garage door","Custom")))
            # Suggested device class is deliberately not a confirmed purpose.
            purpose=opts.get("purpose")
            fields[vol.Required("purpose",default=purpose) if purpose else vol.Required("purpose")]=vol.In(purposes)
            fields[vol.Optional("custom_purpose",default=opts.get("custom_purpose",""))]=str
            fields[vol.Required("open_value",default=opts.get("open_value","on"))]=str
            fields[vol.Required("closed_value",default=opts.get("closed_value","off"))]=str
            fields[vol.Required("include_safety",default=opts.get("include_safety",False))]=bool
        fields[vol.Required("confirm",default=False)]=bool
        errors={}
        if user_input is not None:
            if user_input.get("confirm") is not True:
                errors["base"]="binding_confirm_required"
            else:
                try:
                    semantics=None
                    if contact:
                        purpose=OpeningPurpose(user_input["purpose"])
                        custom=user_input.get("custom_purpose","")
                        if type(custom) is not str or (purpose!=OpeningPurpose.CUSTOM and custom.strip()):
                            raise ValueError("Invalid custom purpose")
                        semantics=ContactSemantics(purpose,user_input["open_value"],user_input["closed_value"],
                                    custom.strip() if purpose==OpeningPurpose.CUSTOM else None)
                    entity=user_input["entity"]
                    if entity not in selectable or type(user_input["name"]) is not str:
                        raise ValueError("Invalid entity selection")
                    # Discovery confirmation cannot substitute a different device.
                    if not manual and entity!=default:
                        raise ValueError("Candidate changed")
                    await self._binding_editor().async_save_opening(view,kind,entity,
                        previous=old.target.id if old else None,name=user_input["name"].strip(),
                        semantics=semantics,include_overview=user_input["include_overview"],
                        include_safety=user_input.get("include_safety",False),manual=manual)
                    return self._binding_done()
                except (KeyError,ValueError,TypeError,RuntimeError,OSError):
                    errors["base"]="binding_save_failed"
        return self.async_show_form(step_id="opening_edit",data_schema=vol.Schema(fields),errors=errors)

    async def async_step_opening_decision(self,user_input=None):
        errors={}
        if user_input is not None:
            if user_input.get("confirm") is not True:
                errors["base"]="binding_confirm_required"
            else:
                try:
                    await self._binding_editor().async_opening_decision(self._binding_view,self._opening_kind,
                        self._opening_selected,self._opening_action)
                    return self._binding_done()
                except (ValueError,TypeError,RuntimeError,OSError):
                    errors["base"]="binding_save_failed"
        return self.async_show_form(step_id="opening_decision",data_schema=vol.Schema({
            vol.Required("confirm",default=False):bool}),errors=errors)

    async def async_step_binding_review(self,user_input=None):
        from .discovery.provider_editor import plan_discovery,import_details,ImportPreviewChanged
        selected,report=plan_discovery(self._binding_view)
        known={b.target for b in self._binding_view.snapshot.bindings}
        new=tuple(b for b in selected if b.target not in known)
        from .binding_labels import group_name,mapping_lines,chinese
        zh=chinese(self.hass)
        mapping="\n".join(group_name(b.target.id.removeprefix("native:"),zh)+": "+
                          "; ".join(mapping_lines(b,self._binding_view.inventory,zh)) for b in new)
        placeholders={"count":str(report.imported),"preserved":str(report.preserved),
                      "unresolved":str(report.unresolved),
                      "details":import_details(report)}
        if not new:
            return self.async_show_form(step_id="binding_review_empty",
                data_schema=vol.Schema({}),description_placeholders=placeholders)
        placeholders["mapping"]=mapping or "—"
        errors={}
        if user_input is not None:
            if user_input.get("confirm") is not True:
                errors["base"]="binding_confirm_required"
            else:
                try:
                    await self._binding_editor().async_confirm_discovery(self._binding_view)
                    return self._binding_done()
                except ImportPreviewChanged:
                    errors["base"]="binding_preview_changed"
                except (ValueError,TypeError,RuntimeError,OSError):
                    errors["base"]="binding_save_failed"
        return self.async_show_form(step_id="binding_review",
            data_schema=vol.Schema({vol.Required("confirm",default=False):bool}),
            description_placeholders=placeholders,errors=errors)

    async def async_step_binding_review_empty(self,user_input=None):
        if user_input is not None:
            return self.async_abort(reason="binding_review_unchanged")
        return await self.async_step_binding_review()

    async def async_step_binding_candidate(self,user_input=None):
        from .discovery.provider_roles import GROUPS
        from .discovery.provider_editor import discovery_candidates
        cid=self._binding_group
        candidates=tuple(b for b in discovery_candidates(self._binding_view.preview)
                         if b.target==GROUPS[cid].target)
        errors={}
        if not candidates:
            return self.async_abort(reason="binding_no_candidates")
        if user_input is not None:
            key=user_input.get("candidate")
            if type(key) is str and key.isascii() and key.isdigit() and len(key)<=8 and int(key)<len(candidates):
                self._binding_candidate=candidates[int(key)]
                return await self.async_step_binding_confirm()
            errors["base"]="binding_invalid"
        from .binding_labels import ORIGINS,localized,mapping_lines,chinese,group_name
        zh=chinese(self.hass)
        choices={str(i):str(i+1)+". "+localized(ORIGINS[b.origin.value],zh)+" · "+
                 group_name(cid,zh)+" · "+"; ".join(mapping_lines(b,self._binding_view.inventory,zh))
                 for i,b in enumerate(candidates)}
        return self.async_show_form(step_id="binding_candidate",data_schema=vol.Schema({
            vol.Required("candidate"):vol.In(choices),
        }),errors=errors)

    async def async_step_binding_confirm(self,user_input=None):
        errors={}
        b=self._binding_candidate
        if user_input is not None:
            if user_input.get("confirm") is not True:
                errors["base"]="binding_confirm_required"
            else:
                try:
                    await self._binding_editor().async_save(self._binding_view,b)
                    return self._binding_done()
                except (ValueError,TypeError,RuntimeError,OSError):
                    errors["base"]="binding_save_failed"
        from .binding_labels import mapping_lines,chinese,group_name
        zh=chinese(self.hass)
        mapping="\n".join(mapping_lines(b,self._binding_view.inventory,zh))
        if b.options:
            mapping+="\n"+"\n".join(k+": "+str(v) for k,v in b.options)
        return self.async_show_form(step_id="binding_confirm",
            data_schema=vol.Schema({vol.Required("confirm",default=False):bool}),
            description_placeholders={"group":group_name(self._binding_group,zh),"mapping":mapping},errors=errors)

    async def async_step_binding_edit(self,user_input=None):
        from .discovery.provider_editor import manual_proposal
        from .discovery.provider_roles import GROUPS
        from .discovery.resolver import IdentityResolver
        cid=self._binding_group
        spec=GROUPS[cid]
        saved=self._binding_view.snapshot.active(spec.target)
        old_options=dict(saved.options) if saved else {}
        resolver=IdentityResolver(self._binding_view.inventory)
        submitted=user_input if user_input is not None else {}
        name=submitted.get("name",saved.name if saved else spec.name)
        if type(name) is not str:
            name=saved.name if saved else spec.name
        fields={vol.Required("name",default=name):str}
        inventory={e.ref.entity_id:e for e in self._binding_view.inventory.entities}
        missing=0
        for role,domain in spec.domains:
            multiple=role in spec.multiple
            old=[]
            for ref in saved.entities_for(role) if saved else ():
                res=resolver.resolve(ref)
                if res.resolved is not None:
                    old.append(res.resolved.entity_id)
                else:
                    missing+=1
            if user_input is not None:
                # Re-display only valid, reviewed choices after an error.
                # A deliberate blank stays blank; do not resurrect old roles.
                value=submitted.get("role_"+role)
                values=[] if value is None or value=="" else value if multiple else [value]
                if (type(values) is list and len(values)<=32
                        and all(type(v) is str and v in inventory
                                and not inventory[v].disabled
                                and v.split(".",1)[0] in domain.split("|") for v in values)
                        and len(set(values))==len(values)):
                    old=values
            marker=(vol.Optional("role_"+role,default=old if multiple else old[0])
                    if old else vol.Optional("role_"+role))
            fields[marker]=self._entity_selector(domain.split("|"),multiple)
        if cid.startswith("home.presence."):
            kind=submitted.get("sensor_kind",old_options.get("sensor_kind"))
            marker=(vol.Required("sensor_kind",default=kind)
                    if kind in ("es3","es5","radar") else vol.Required("sensor_kind"))
            fields[marker]=vol.In(("es3","es5","radar"))
        if cid=="home.utility":
            for key in ("e1_label","e2_label"):
                value=submitted.get(key,old_options.get(key,""))
                fields[vol.Optional(key,default=value if type(value) is str else old_options.get(key,""))]=str
        fields[vol.Required("confirm",default=False)]=bool
        errors={}
        if user_input is not None:
            if user_input.get("confirm") is not True:
                errors["base"]="binding_confirm_required"
            else:
                try:
                    selections={}
                    for role,_ in spec.domains:
                        value=user_input.get("role_"+role)
                        if value is None or value=="":
                            selections[role]=[]
                        elif role in spec.multiple:
                            if type(value) is not list:
                                raise ValueError("Invalid multi-entity selection")
                            selections[role]=value
                        else:
                            if type(value) is not str:
                                raise ValueError("Invalid single entity selection")
                            selections[role]=[value]
                    options={}
                    for key in ("sensor_kind","e1_label","e2_label"):
                        if user_input.get(key):
                            options[key]=user_input[key]
                    chosen=manual_proposal(self._binding_view,cid,selections,
                        name=user_input["name"].strip(),options=options)
                    await self._binding_editor().async_save(self._binding_view,chosen)
                    return self._binding_done()
                except (KeyError,ValueError,TypeError,RuntimeError,OSError,AttributeError):
                    errors["base"]="binding_save_failed"
        from .binding_labels import group_name,chinese
        return self.async_show_form(step_id="binding_edit",data_schema=vol.Schema(fields),
            description_placeholders={"group":group_name(cid,chinese(self.hass)),"missing":str(missing)},errors=errors)

    async def async_step_binding_decision(self,user_input=None):
        errors={}
        if user_input is not None:
            if user_input.get("confirm") is not True:
                errors["base"]="binding_confirm_required"
            else:
                try:
                    editor=self._binding_editor()
                    if self._binding_action=="exclude":
                        await editor.async_exclude(self._binding_view,self._binding_group)
                    elif self._binding_action=="restore":
                        await editor.async_clear(self._binding_view,self._binding_group)
                    else:
                        raise ValueError("Invalid decision")
                    return self._binding_done()
                except (ValueError,TypeError,RuntimeError,OSError):
                    errors["base"]="binding_save_failed"
        from .binding_labels import group_name,chinese,localized,ACTIONS
        zh=chinese(self.hass)
        return self.async_show_form(step_id="binding_decision",
            data_schema=vol.Schema({vol.Required("confirm",default=False):bool}),
            description_placeholders={"group":group_name(self._binding_group,zh),
                                      "action":localized(ACTIONS[self._binding_action],zh)},errors=errors)

    async def _history_preview(self,config):
        from .providers.utilities.history_audit import async_preview
        return await async_preview(self.hass,config)

    async def _history_candidates(self):
        from .providers.utilities.history_sources import discover_sgcc_selectors
        import sqlite3
        try:
            return await self.hass.async_add_executor_job(discover_sgcc_selectors,self.hass.config.config_dir)
        except (AttributeError,ValueError,TypeError,RuntimeError,OSError,sqlite3.Error):
            return ()

    async def async_step_history_config(self,user_input=None):
        from .providers.utilities.history_audit import config_from_options,source_defaults
        from .binding_labels import chinese
        defaults=source_defaults(self._binding_view,self._history_base)
        keys=("history_sgcc_primary","history_sgcc_secondary","history_crcgas")
        errors={}
        if user_input is not None:
            try:
                if any(type(user_input.get(k,"")) is not str for k in keys[:2]):
                    raise ValueError("Invalid source selector")
                selected={k:user_input.get(k,"").strip() for k in keys[:2]}
                selected[keys[2]]=user_input.get(keys[2],False)
                config=config_from_options(selected)
            except (ValueError,TypeError):
                errors["base"]="history_invalid"
            else:
                self._history_selected=selected
                try:
                    original=config_from_options(self._history_base)
                except (ValueError,TypeError):
                    original=None  # Permit explicit correction of invalid old options.
                self._history_changed=config!=original
                try:
                    self._history_reports=await self._history_preview(config)
                    self._history_preview_failed=False
                except (ValueError,TypeError,RuntimeError,OSError,TimeoutError,KeyError):
                    self._history_reports=()
                    self._history_preview_failed=True
                return await self.async_step_history_confirm()
        # Candidate discovery is advisory and never chooses an account.
        if not hasattr(self,"_history_discovered"):
            self._history_discovered=await self._history_candidates()
        zh=chinese(self.hass)
        values={k:defaults.get(k,False if k==keys[2] else "") for k in keys}
        if user_input is not None:
            values.update({k:user_input[k] for k in keys[:2] if type(user_input.get(k)) is str})
            if type(user_input.get(keys[2])) is bool:
                values[keys[2]]=user_input[keys[2]]
        candidates=" · ".join(self._history_discovered[:32]) or ("暂无可识别候选，可手动填写" if zh else "No identified candidates; manual entry available")
        if len(self._history_discovered)>32:
            candidates+=(" · 仅显示前32项" if zh else " · first 32 shown")
        settings=self._history_settings
        return self.async_show_form(step_id="history_config",data_schema=vol.Schema({
            vol.Optional(keys[0],default=values[keys[0]]):str,
            vol.Optional(keys[1],default=values[keys[1]]):str,
            vol.Required(keys[2],default=values[keys[2]]):bool,
        }),description_placeholders={"candidates":candidates,
             "primary":settings.get("primary_label") or ("主账户" if zh else "Primary account"),
             "secondary":settings.get("secondary_label") or ("第二账户" if zh else "Second account")},errors=errors)

    async def async_step_history_confirm(self,user_input=None):
        from .history_labels import format_reports
        from .binding_labels import chinese
        if not self._history_changed:
            return await self.async_step_history_result(user_input)
        errors={}
        if user_input is not None:
            if user_input.get("confirm") is not True:
                errors["base"]="binding_confirm_required"
            elif (dict(self.config_entry.options)!=self._history_base or
                  effective_settings(self.config_entry)!=self._history_settings):
                errors["base"]="settings_changed"
            else:
                options={**self._history_base,**self._history_selected}
                return self.async_create_entry(title="",data=native_options(options))
        report=format_reports(self._history_reports,self._history_settings,
                              chinese(self.hass),failed=self._history_preview_failed)
        return self.async_show_form(step_id="history_confirm",data_schema=vol.Schema({
            vol.Required("confirm",default=False):bool
        }),description_placeholders={"report":report},errors=errors)

    async def async_step_history_result(self,user_input=None):
        from .history_labels import format_reports
        from .binding_labels import chinese
        if self._history_changed:
            return self.async_abort(reason="binding_unavailable")
        if user_input is not None:
            # Abort completes a read-only options flow without updating the
            # config entry or invoking its reload listener.
            return self.async_abort(reason="history_unchanged")
        report=format_reports(self._history_reports,self._history_settings,
                              chinese(self.hass),failed=self._history_preview_failed)
        return self.async_show_form(step_id="history_result",data_schema=vol.Schema({}),
            description_placeholders={"report":report})
