"""Nexora independent conversation agent."""
import json
import logging
from pathlib import Path

from homeassistant.components import conversation
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady

from .menu import Menu
from .runtime_mode import independent_enabled,effective_settings,native_options

DOMAIN = "nexora"
_LOGGER = logging.getLogger(__name__)

def load_catalogs():
    """Only the built-in catalogs are used by the Beta runtime."""
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((Path(__file__).parent/"catalogs").glob("*.json"))]

async def async_setup_entry(hass, entry):
    # A compatibility entry must be migrated on Alpha.9. Never guess its
    # configuration, write a cutover marker or silently expose an empty menu.
    if not independent_enabled(entry):
        raise ConfigEntryError(
            "Nexora requires independent Native migration before Beta.1. "
            "Return to v1.0.0-alpha.9, confirm bindings and history sources, "
            "enable independent Native mode, and verify queries before upgrading."
        )
    return await _async_setup_independent(hass,entry)

async def _async_setup_independent(hass,entry):
    from .independent_agent import IndependentAgent
    from .independent import IndependentRuntime
    from .discovery.provider_editor import get_editor
    from .scene_layout import build_layout
    try:
        settings=effective_settings(entry)
        settings["secondary"]=settings.get("secondary") or settings.get("secondary_label") or "第二账户"
        catalogs=await hass.async_add_executor_job(load_catalogs)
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
