"""Nexora independent conversation agent."""
import json
from pathlib import Path

from homeassistant.components import conversation
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady

from .menu import Menu
from .runtime_mode import effective_settings,validate_setup_settings

DOMAIN = "nexora"

def load_catalogs():
    """Only the built-in catalogs are used by the Native runtime."""
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((Path(__file__).parent/"catalogs").glob("*.json"))]

async def async_setup_entry(hass, entry):
    try:
        settings=validate_setup_settings(effective_settings(entry),entry.entry_id)
    except (TypeError,ValueError,KeyError) as err:
        raise ConfigEntryError("Invalid Nexora account or fallback settings") from err
    from .independent_agent import IndependentAgent
    from .independent import IndependentRuntime
    from .discovery.provider_editor import get_editor,async_release_editor
    from .scene_layout import build_layout
    editor=None
    try:
        settings["secondary"]=settings.get("secondary") or settings.get("secondary_label") or "第二账户"
        catalogs=await hass.async_add_executor_job(load_catalogs)
        menu=Menu(catalogs,settings=settings)
        menu.install_scene_layout(build_layout(menu))
        editor=get_editor(hass,entry.entry_id)
        runtime=await hass.async_add_executor_job(IndependentRuntime.from_hass,hass,entry,editor,settings)
        agent=IndependentAgent(hass,entry.entry_id,menu,settings["fallback_agent"],runtime)
    except (ValueError,TypeError,KeyError,OSError) as err:
        if editor is not None:
            await async_release_editor(hass,entry.entry_id)
        raise ConfigEntryNotReady("Invalid independent Nexora configuration") from err
    # Setup must not rewrite persisted configuration or binding choices.
    conversation.async_set_agent(hass,entry,agent)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True

async def _async_reload_entry(hass,entry):
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass, entry):
    try:
        agent=conversation.async_get_agent(hass,entry.entry_id)
    except (KeyError,ValueError):
        agent=None
    if agent is not None:
        await agent.async_close()
    from .discovery.provider_editor import async_release_editor
    await async_release_editor(hass,entry.entry_id)
    conversation.async_unset_agent(hass, entry)
    return True


async def async_remove_entry(hass, entry):
    """Permanent HA entry removal, not a reload or disable operation."""
    from .discovery.provider_editor import async_release_editor
    from .discovery.storage import async_remove_storage
    # HA has already removed the entry from the registry before this hook.
    # Retire any editor left by an unloaded/failed entry before deleting.
    # Do not inspect, migrate, or delete any external history source.
    await async_release_editor(hass,entry.entry_id)
    await async_remove_storage(hass,entry.entry_id)
