"""Local single-rate supply setup."""
import math
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

class EnergyCostFlow(config_entries.ConfigFlow, domain="energycost"):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            meter = user_input["meter"]
            state = self.hass.states.get(meter)
            if (math.isfinite(user_input["rate"]) and state and state.attributes.get("device_class") == "energy"
                    and state.attributes.get("state_class") in ("total_increasing", "total")
                    and state.attributes.get("unit_of_measurement") in ("Wh", "kWh")):
                self._async_abort_entries_match({"meter": meter})
                return self.async_create_entry(title=user_input["name"], data=user_input)
            errors["meter"] = "invalid_meter"
        return self.async_show_form(step_id="user", errors=errors, data_schema=vol.Schema({
            vol.Required("name", default="EnergyCost"): vol.All(str, vol.Length(min=1)),
            vol.Required("meter"): EntitySelector(EntitySelectorConfig(
                filter={"domain": "sensor", "device_class": "energy"})),
            vol.Required("rate"): vol.All(vol.Coerce(float), vol.Range(min=0)),
        }))
