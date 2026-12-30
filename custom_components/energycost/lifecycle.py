"""Reconcile only entities belonging to this EnergyCost supply."""


def payment_enabled(options, month):
    """Only a confirmed pair of prices for this month supports the switch."""
    row = options.get("schedule", {}).get(month, {})
    return bool(not options.get("end") and options.get("monthly")
                and row.get("ontime") and row.get("late"))


def changes(rows, platform, prefix, active, integration):
    """Preserve user choices, registry IDs, custom names and recorder history."""
    for row in rows:
        if (row.platform != "energycost" or row.domain != platform
                or not row.unique_id.startswith(prefix)):
            continue
        if row.unique_id in active:
            if row.disabled_by == integration:
                yield row.entity_id, None
        elif row.disabled_by is None:
            yield row.entity_id, integration


def register(hass, entry, platform, entities, add):
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    rows = er.async_entries_for_config_entry(registry, entry.entry_id)
    active = {entity.unique_id for entity in entities}
    for entity_id, disabled in list(changes(
            rows, platform, entry.entry_id + "_", active, er.RegistryEntryDisabler.INTEGRATION)):
        registry.async_update_entity(entity_id, disabled_by=disabled)
    if entities:
        add(entities)
