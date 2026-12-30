"""Monthly on-time payment control. Never infer discounts from provider names."""
from zoneinfo import ZoneInfo

from homeassistant.components.switch import SwitchEntity
from homeassistant.util import dt as dt_util

from .lifecycle import payment_enabled, register


async def async_setup_entry(hass, entry, async_add_entities):
    controls = []
    month = dt_util.now(ZoneInfo("Europe/Athens")).date().isoformat()[:7]
    if payment_enabled(entry.options, month):
        control = Payment(entry)
        entry.runtime_data["payment"] = control
        controls.append(control)
    register(hass, entry, "switch", controls, async_add_entities)


class Payment(SwitchEntity):
    _attr_should_poll = False

    def __init__(self, entry):
        self._attr_unique_id = f"{entry.entry_id}_on_time"
        self._attr_name = f"{entry.title} On time payment"
        self.runtime = entry.runtime_data

    @property
    def available(self):
        return self.runtime.get("cycle", {}).get("paid") is not None

    @property
    def is_on(self):
        return self.runtime.get("cycle", {}).get("paid")

    async def _change(self, paid):
        if not self.available:
            return
        month = self.runtime["cycle"]["price_month"]
        state = self.runtime["data"]["cycle_state"]
        state.setdefault("payment", {})[month] = paid
        self.runtime["refresh"]()
        await self.runtime["store"].async_save(self.runtime["data"])

    async def async_turn_on(self, **kwargs):
        await self._change(True)

    async def async_turn_off(self, **kwargs):
        await self._change(False)
