"""Monthly budget control."""
from homeassistant.components.number import NumberEntity, NumberMode

from .lifecycle import register


async def async_setup_entry(hass, entry, async_add_entities):
    live = entry.options and not entry.options.get("end")
    register(hass, entry, "number", [Budget(entry)] if live else [], async_add_entities)


class Budget(NumberEntity):
    _attr_native_unit_of_measurement = "EUR"
    _attr_native_min_value = 0
    _attr_native_max_value = 1000000
    _attr_native_step = 0.01
    _attr_mode = NumberMode.BOX
    _attr_should_poll = False

    def __init__(self, entry):
        self._attr_unique_id = f"{entry.entry_id}_monthly_budget"
        self._attr_name = f"{entry.title} Monthly budget"
        self._entry_id = entry.entry_id
        self.runtime = entry.runtime_data
        self._attr_native_value = self.runtime["data"].get("budget", 0)

    async def async_set_native_value(self, value):
        was_enabled = bool(self._attr_native_value)
        self._attr_native_value = round(value, 2)
        self.runtime["data"]["budget"] = self._attr_native_value
        await self.runtime["store"].async_save(self.runtime["data"])
        self.async_write_ha_state()
        if was_enabled != bool(self._attr_native_value):
            self.hass.config_entries.async_schedule_reload(self._entry_id)
        else:
            self.runtime["refresh"]()
