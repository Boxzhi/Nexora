"""Configure a fallback agent and local account labels."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import conversation

class ConfigFlow(config_entries.ConfigFlow, domain="nexora"):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        return NexoraOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")
        if user_input is not None:
            data = {key: value.strip() for key, value in user_input.items()}
            try:
                agent = conversation.async_get_agent(self.hass, data["fallback_agent"])
            except (ValueError, KeyError):
                agent = None
            if agent is None:
                errors["fallback_agent"] = "invalid_agent"
            elif any(len(data.get(key, "")) > 40 for key in ("primary_label", "secondary_label", "secondary")):
                errors["base"] = "invalid_label"
            elif not data.get("primary_label"):
                errors["primary_label"] = "invalid_label"
            else:
                return self.async_create_entry(title="Nexora", data=data)
        defaults = user_input or {}
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("fallback_agent", default=defaults.get("fallback_agent", "conversation.home_assistant")): str,
            vol.Required("primary_label", default=defaults.get("primary_label", "主账户")): str,
            vol.Optional("secondary_label", default=defaults.get("secondary_label", "第二账户")): str,
            vol.Optional("secondary", default=defaults.get("secondary", "")): str,
        }), errors=errors)

class NexoraOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self,user_input=None):
        if user_input is not None:
            # Preserve unrelated current options.
            return self.async_create_entry(title="",data={**self.config_entry.options,
                "native_lights":user_input["native_lights"] is True,
                "native_appliances":user_input["native_appliances"] is True,
                "native_utilities":user_input["native_utilities"] is True,
                "native_home":user_input["native_home"] is True})
        return self.async_show_form(step_id="init",data_schema=vol.Schema({
            vol.Required("native_lights",default=self.config_entry.options.get("native_lights",False)):bool,
            vol.Required("native_appliances",default=self.config_entry.options.get("native_appliances",False)):bool,
            vol.Required("native_utilities",default=self.config_entry.options.get("native_utilities",False)):bool,
            vol.Required("native_home",default=self.config_entry.options.get("native_home",False)):bool
        }))
