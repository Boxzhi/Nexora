"""Nexora opt-in conversation agent."""
import json
import logging
from pathlib import Path

from homeassistant.components import conversation
from homeassistant.exceptions import ConfigEntryNotReady

from .menu import Menu
from .runtime_mode import independent_enabled,effective_settings,native_options

DOMAIN = "nexora"
_LOGGER = logging.getLogger(__name__)

def load_catalogs(local):
    """Load built-in and administrator-supplied catalogs at entry setup."""
    if local is None:
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((Path(__file__).parent/"catalogs").glob("*.json"))]
    import yaml
    paths = [Path(__file__).parent / "catalogs"]
    if local is not None:
        paths.append(Path(local))
    result = []
    for directory in paths:
        for path in sorted(directory.iterdir()) if directory.is_dir() else []:
            if path.suffix not in (".json", ".yaml", ".yml"):
                continue
            if path.stat().st_size > 2_000_000:
                raise ValueError("Catalog too large")
            with path.open(encoding="utf-8") as stream:
                try:
                    result.append(json.load(stream) if path.suffix == ".json" else yaml.safe_load(stream))
                except yaml.YAMLError as err:
                    raise ValueError("Invalid YAML catalog") from err
    return result

def load_bindings(path):
    import yaml
    from .capability import validate_bindings
    p=Path(path)
    if not p.is_file():
        return {}
    if p.stat().st_size>1_000_000:
        raise ValueError("Bindings too large")
    with p.open(encoding="utf-8") as stream:
        try:
            return validate_bindings(yaml.safe_load(stream) or {})
        except yaml.YAMLError as err:
            raise ValueError("Invalid bindings YAML") from err

async def async_setup_entry(hass, entry):
    if independent_enabled(entry):
        return await _async_setup_independent(hass,entry)
    from .legacy_agent import NexoraAgent
    try:
        catalogs = await hass.async_add_executor_job(load_catalogs, hass.config.path("nexora", "catalogs"))
        menu = Menu(catalogs, settings=entry.data)
        from .scene_layout import build_layout
        try:
            menu.install_scene_layout(build_layout(menu))
        except (ValueError, KeyError, TypeError):
            # A conflicting custom catalog must not remove the existing
            # individual query menu or prevent the integration from loading.
            _LOGGER.warning("Nexora scene layout unavailable; retaining detailed menu",exc_info=True)
        bindings = await hass.async_add_executor_job(load_bindings, hass.config.path('nexora','bindings.yaml'))
    except (ValueError, TypeError, KeyError, OSError) as err:
        _LOGGER.error("Nexora catalog initialization failed: %s", type(err).__name__)
        raise ConfigEntryNotReady("Invalid Nexora catalog") from err
    agent = NexoraAgent(hass, entry.entry_id, menu, entry.data["fallback_agent"], bindings)
    if entry.options.get("native_lights") is True:
        from .providers.lights.bridge import NativeLightsBridge
        agent.native_lights=NativeLightsBridge()
    if entry.options.get("native_appliances") is True:
        from .providers.appliances.bridge import NativeApplianceBridge
        agent.native_appliances=NativeApplianceBridge()
    if entry.options.get("native_utilities") is True:
        from .providers.utilities.bridge import NativeUtilityBridge
        from .providers.utilities.contract import registry
        contracts=await hass.async_add_executor_job(registry)
        agent.native_utilities=NativeUtilityBridge(contracts=contracts)
    if entry.options.get("native_home") is True:
        from .providers.home.bridge import NativeHomeBridge
        from .providers.home.contract import registry
        contracts=await hass.async_add_executor_job(registry)
        agent.native_home=NativeHomeBridge(contracts=contracts)
    conversation.async_set_agent(hass, entry, agent)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True

async def _async_setup_independent(hass,entry):
    from .independent_agent import IndependentAgent
    from .independent import IndependentRuntime
    from .discovery.provider_editor import get_editor
    from .scene_layout import build_layout
    try:
        settings=effective_settings(entry)
        settings["secondary"]=settings.get("secondary") or settings.get("secondary_label") or "第二账户"
        catalogs=await hass.async_add_executor_job(load_catalogs,None)
        menu=Menu(catalogs,settings=settings)
        menu.install_scene_layout(build_layout(menu))
        editor=get_editor(hass,entry.entry_id)
        runtime=await hass.async_add_executor_job(IndependentRuntime.from_hass,hass,entry,editor,settings)
        agent=IndependentAgent(hass,entry.entry_id,menu,settings["fallback_agent"],runtime)
    except (ValueError,TypeError,KeyError,OSError) as err:
        raise ConfigEntryNotReady("Invalid independent Nexora configuration") from err
    # Remove only obsolete switches after successful native setup, before
    # registering our reload listener. Keep the cutover marker and all data.
    options=native_options(entry.options)
    if options!=dict(entry.options):
        hass.config_entries.async_update_entry(entry,options=options)
    conversation.async_set_agent(hass,entry,agent)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True

async def _async_reload_entry(hass,entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass, entry):
    agent=conversation.async_get_agent(hass,entry.entry_id)
    runtime=getattr(agent,"runtime",None)
    if runtime is not None:
        runtime.closed=True
    conversation.async_unset_agent(hass, entry)
    return True
