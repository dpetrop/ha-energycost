"""Monthly budget alerts."""
from homeassistant.components.binary_sensor import BinarySensorEntity

from .lifecycle import register


async def async_setup_entry(hass, entry, async_add_entities):
    keys = []
    if entry.options and not entry.options.get("end"):
        if entry.runtime_data["data"].get("budget"):
            keys.extend(["budget_exceeded", "budget_at_risk"])
        if entry.options.get("windows"):
            keys.append("free_energy_now")
    register(hass, entry, "binary_sensor", [Flag(entry, key) for key in keys], async_add_entities)


class Flag(BinarySensorEntity):
    _attr_should_poll = False

    def __init__(self, entry, key):
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = f"{entry.title} {key.replace('_', ' ').capitalize()}"
        self._runtime = entry.runtime_data
        self._key = key
        self._runtime["flags"][key] = self

    @property
    def is_on(self):
        return self._runtime.get(self._key)
