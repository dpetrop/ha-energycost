"""Monthly budget alerts."""
from homeassistant.components.binary_sensor import BinarySensorEntity


async def async_setup_entry(hass, entry, async_add_entities):
    if entry.options and not entry.options.get("end"):
        keys = ["budget_exceeded", "budget_at_risk"]
        if entry.options.get("windows"):
            keys.append("free_energy_now")
        async_add_entities([Flag(entry, key) for key in keys])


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
