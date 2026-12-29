"""Supply price for a manual single-rate contract."""
from homeassistant.components.sensor import SensorEntity

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([SupplyRate(entry)])


class SupplyRate(SensorEntity):
    _attr_should_poll = False
    _attr_native_unit_of_measurement = "EUR/kWh"
    _attr_icon = "mdi:currency-eur"

    def __init__(self, entry):
        self._attr_unique_id = f"{entry.entry_id}_supply_rate"
        self._attr_name = f"{entry.title} Supply rate"
        self._attr_native_value = entry.data["rate"]
        self._attr_extra_state_attributes = {"meter": entry.data["meter"], "source": "manual"}
