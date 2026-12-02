"""Configure a fallback agent and local account labels."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import conversation
from .runtime_mode import independent_enabled,native_options,effective_settings,BASIC_KEYS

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
                    return self.async_create_entry(title="Nexora",data={**data,"independent_native_default":True})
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
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
        return self.async_show_menu(step_id="init",menu_options=["basic","bindings","history","runtime_diagnostics"])

    async def async_step_runtime_diagnostics(self,user_input=None):
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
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
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
        try:
            self._binding_view=await self._binding_editor().async_open()
        except (ValueError,TypeError,RuntimeError,OSError):
            return self.async_abort(reason="binding_unavailable")
        from .discovery.provider_editor import plan_retire_history
        _,old=plan_retire_history(self._binding_view.snapshot,{"h.j","h.l","h.g"})
        self._binding_has_retired=bool(old)
        return self.async_show_menu(step_id="bindings",menu_options=[
            "binding_utility","binding_lights","binding_appliance","binding_home",
            "binding_review_start","binding_maintenance"])

    async def _binding_category_step(self,category):
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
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
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
        try:
            self._binding_view=await self._binding_editor().async_open()
        except (ValueError,TypeError,RuntimeError,OSError):
            return self.async_abort(reason="binding_unavailable")
        return await self.async_step_binding_review()

    async def async_step_binding_maintenance(self,user_input=None):
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
        if not hasattr(self,"_binding_has_retired"):
            return self.async_abort(reason="binding_unavailable")
        actions=["binding_import_start"]
        if self._binding_has_retired:
            actions.append("binding_retire_start")
        return self.async_show_menu(step_id="binding_maintenance",menu_options=actions)

    async def async_step_binding_import_start(self,user_input=None):
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
        try:
            self._binding_view=await self._binding_editor().async_open(include_legacy=True)
        except (ValueError,TypeError,RuntimeError,OSError):
            return self.async_abort(reason="binding_unavailable")
        return await self.async_step_binding_import()

    async def async_step_binding_retire_start(self,user_input=None):
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
        try:
            self._binding_view=await self._binding_editor().async_open()
        except (ValueError,TypeError,RuntimeError,OSError):
            return self.async_abort(reason="binding_unavailable")
        self._retire_base=dict(self.config_entry.options)
        return await self.async_step_retire_history()

    async def async_step_history(self,user_input=None):
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
        try:
            self._binding_view=await self._binding_editor().async_open()
        except (ValueError,TypeError,RuntimeError,OSError):
            return self.async_abort(reason="binding_unavailable")
        self._history_base=dict(self.config_entry.options)
        self._history_discovered=await self._history_candidates()
        return await self.async_step_history_config()

    async def async_step_basic(self,user_input=None):
        defaults={"fallback_agent":"conversation.home_assistant","primary_label":"主账户",
                  "secondary_label":"第二账户","secondary":""}
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
        settings=effective_settings(self.config_entry)
        if user_input is None:
            self._basic_base=dict(self.config_entry.options)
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
            elif dict(self.config_entry.options)!=self._basic_base:
                errors["base"]="binding_save_failed"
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
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="migration_required")
        if not hasattr(self,"_binding_category"):
            return self.async_abort(reason="binding_unavailable")
        zh=chinese(self.hass)
        choices=group_choices(self._binding_view,self._binding_category,zh)
        errors={}
        if user_input is not None:
            action=user_input.get("action")
            cid=user_input.get("group")
            if action in ACTIONS and cid in choices:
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
                      "unresolved":str(report.unresolved),"mapping":mapping or "—",
                      "details":import_details(report)}
        if not new:
            return self.async_show_form(step_id="binding_review_empty",
                data_schema=vol.Schema({}),description_placeholders=placeholders)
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
            return self._binding_done()
        return await self.async_step_binding_review()

    async def async_step_binding_candidate(self,user_input=None):
        from .discovery.provider_roles import GROUPS
        cid=self._binding_group
        candidates=tuple(b for b in self._binding_view.preview.proposals
                         if b.target==GROUPS[cid].target and b.roles)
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
        fields={vol.Required("name",default=saved.name if saved else spec.name):str}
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
            marker=(vol.Optional("role_"+role,default=old if multiple else old[0])
                    if old else vol.Optional("role_"+role))
            fields[marker]=self._entity_selector(domain.split("|"),multiple)
        if cid.startswith("home.presence."):
            marker=(vol.Required("sensor_kind",default=old_options["sensor_kind"])
                    if "sensor_kind" in old_options else vol.Required("sensor_kind"))
            fields[marker]=vol.In(("es3","es5","radar"))
        if cid=="home.utility":
            for key in ("e1_label","e2_label"):
                fields[vol.Optional(key,default=old_options.get(key,""))]=str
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

    async def async_step_binding_import(self,user_input=None):
        from .core.bindings import BindingOrigin
        from .discovery.provider_editor import preview_import,import_details,ImportPreviewChanged
        preview=self._binding_view.preview
        legacy=tuple(b for b in preview.proposals if b.origin==BindingOrigin.LEGACY)
        report=preview_import(self._binding_view)
        placeholders={"count":str(len(legacy)),"issues":str(len(preview.issues)),
                      "imported":str(report.imported),"preserved":str(report.preserved),
                      "unresolved":str(report.unresolved)}
        if report.unresolved:
            placeholders["details"]=import_details(report)
        if not report.imported:
            # This is informational: never commit a stale or empty review.
            # Reopening the editor is required to review newly available roles.
            return self.async_show_form(step_id="binding_import_noop_skipped" if report.unresolved else "binding_import_noop",
                data_schema=vol.Schema({}),description_placeholders=placeholders)
        errors={}
        if user_input is not None:
            if user_input.get("confirm") is not True:
                errors["base"]="binding_confirm_required"
            else:
                try:
                    self._binding_import_report=await self._binding_editor().async_import(self._binding_view)
                    return await self.async_step_binding_result()
                except ImportPreviewChanged:
                    errors["base"]="binding_preview_changed"
                except (ValueError,TypeError,RuntimeError,OSError):
                    errors["base"]="binding_save_failed"
        return self.async_show_form(step_id="binding_import" if report.unresolved else "binding_import_clean",
            data_schema=vol.Schema({vol.Required("confirm",default=False):bool}),
            description_placeholders=placeholders,errors=errors)

    async def async_step_binding_import_clean(self,user_input=None):
        return await self.async_step_binding_import(user_input)

    async def async_step_binding_import_noop(self,user_input=None):
        if user_input is not None:
            return self._binding_done()
        return await self.async_step_binding_import()

    async def async_step_binding_import_noop_skipped(self,user_input=None):
        return await self.async_step_binding_import_noop(user_input)

    async def async_step_binding_result(self,user_input=None):
        if user_input is not None:
            return self._binding_done()
        from .discovery.provider_editor import import_details
        r=self._binding_import_report
        placeholders={"imported":str(r.imported),"preserved":str(r.preserved),"unresolved":str(r.unresolved)}
        if r.unresolved:
            placeholders["details"]=import_details(r)
        return self.async_show_form(step_id="binding_result" if r.unresolved else "binding_result_clean",
            data_schema=vol.Schema({}),description_placeholders=placeholders)

    async def async_step_binding_result_clean(self,user_input=None):
        return await self.async_step_binding_result(user_input)

    async def _history_preview(self,config):
        from .providers.utilities.history_audit import async_preview
        return await async_preview(self.hass,self._binding_view,config,allow_direct=True)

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
        settings=effective_settings(self.config_entry)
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
            elif dict(self.config_entry.options)!=self._history_base:
                errors["base"]="binding_save_failed"
            else:
                options={**self._history_base,**self._history_selected}
                return self.async_create_entry(title="",data=native_options(options))
        report=format_reports(self._history_reports,effective_settings(self.config_entry),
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
        report=format_reports(self._history_reports,effective_settings(self.config_entry),
                              chinese(self.hass),failed=self._history_preview_failed)
        return self.async_show_form(step_id="history_result",data_schema=vol.Schema({}),
            description_placeholders={"report":report})

    async def _retire_plan(self):
        from .discovery.provider_editor import plan_retire_history
        from .providers.utilities.history_audit import config_from_options
        config=config_from_options(self._retire_base)
        reports=await self._history_preview(config)
        ready={r.role for r in reports if r.status=="source_ready" and config.configured(r.role)}
        _,plan=plan_retire_history(self._binding_view.snapshot,ready)
        return ready,plan

    async def async_step_retire_history(self,user_input=None):
        if not independent_enabled(self.config_entry):
            return self.async_abort(reason="binding_unavailable")
        errors={}
        if user_input is None:
            try:
                _,self._retire_reviewed=await self._retire_plan()
            except (ValueError,TypeError,RuntimeError,OSError,TimeoutError,KeyError):
                return self.async_abort(reason="binding_unavailable")
            if not self._retire_reviewed:
                return self.async_show_form(step_id="retire_history_noop",data_schema=vol.Schema({}))
        elif user_input.get("confirm") is not True:
            errors["base"]="binding_confirm_required"
        else:
            try:
                if dict(self.config_entry.options)!=self._retire_base:
                    raise ValueError("Source configuration changed")
                ready,plan=await self._retire_plan()
                if plan!=self._retire_reviewed or dict(self.config_entry.options)!=self._retire_base:
                    raise ValueError("Retirement preview changed")
                await self._binding_editor().async_retire_history(self._binding_view,ready,plan)
                return self._binding_done()
            except (ValueError,TypeError,RuntimeError,OSError,TimeoutError,KeyError):
                errors["base"]="binding_save_failed"
        return self.async_show_form(step_id="retire_history",
            data_schema=vol.Schema({vol.Required("confirm",default=False):bool}),
            description_placeholders={"roles":"\n".join(f"{cid}: {entity}" for cid,_,entity in self._retire_reviewed)},
            errors=errors)

    async def async_step_retire_history_noop(self,user_input=None):
        if user_input is not None:
            return self._binding_done()
        return await self.async_step_retire_history()
