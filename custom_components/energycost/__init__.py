"""Local EnergyCost state, scoped to one supply."""
from pathlib import Path

from homeassistant.const import Platform
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers.storage import Store
from homeassistant.helpers import config_validation as cv

CONFIG_SCHEMA = cv.config_entry_only_config_schema('energycost')

PLATFORMS = [Platform.SENSOR, Platform.NUMBER, Platform.BINARY_SENSOR]


async def async_setup(hass, config):
    """Serve only the bundled frontend module, once per HA start."""
    if "frontend" in hass.config.components:
        from homeassistant.components.frontend import add_extra_js_url

        url = "/energycost-assets/energycost.js"
        module = Path(__file__).parent / "frontend" / "energycost.js"
        await hass.http.async_register_static_paths([StaticPathConfig(url, str(module), False)])
        add_extra_js_url(hass, url + "?v=1.0.0")
    return True


async def async_setup_entry(hass, entry):
    store = Store(hass, 1, f"energycost.{entry.entry_id}")
    data = await store.async_load() or {}
    entry.runtime_data = {"store": store, "data": data, "flags": {}}
    entry.async_on_unload(entry.add_update_listener(reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass, entry):
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    runtime = entry.runtime_data
    await runtime["store"].async_save(runtime["data"])
    return True


async def async_remove_entry(hass, entry):
    await Store(hass, 1, f"energycost.{entry.entry_id}").async_remove()


async def reload_entry(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)
