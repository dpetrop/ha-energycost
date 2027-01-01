"""Event-driven estimates from a cumulative import meter."""
from time import monotonic
from datetime import date, timedelta
from decimal import Decimal
from homeassistant.components import persistent_notification
from homeassistant.components.sensor import SensorEntity
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_change, async_track_time_interval
from homeassistant.util import dt as dt_util

from .dual import ATHENS
from .reminders import reminder, content, mark_sent, send_push
from .virtual import sample, watts, register_kwh
from .billing import LOW_GRID, MOVEMENTS, number, signed
from .settlement import settle
from .solar_cycles import supported
from .solar import windows, slot
from .live import update
from .cycles import enabled
from .tracking import tree
from .lifecycle import payment_enabled, register

GROUPS = {
    "supply": "fixed energy reduced discount service free_service supply",
    "regulated": "transmission network capacity yko1 yko2 yko3 etmear regulated",
    "full": "excise fee vat municipal city tap ert other",
}


async def async_setup_entry(hass, entry, async_add_entities):
    p = entry.options
    notification_id = f"energycost_settlement_{entry.entry_id}"
    if not p.get("settlement_alert"):
        persistent_notification.async_dismiss(hass, notification_id)
    meter = entry.data["meter"]
    rate = Metric(entry, "supply_rate", "EUR/kWh")
    raw_rate = p.get("rate", entry.data.get("rate"))
    rate.set_value(Decimal(str(raw_rate).replace(",", ".")) if raw_rate is not None else None)
    rate._attr_extra_state_attributes = {"meter": meter, "source": p.get("source", "manual"),
                                         "contract": p.get("contract_name", "")}
    virtual = bool(entry.data.get("solar_power"))
    extra = virtual_meters(hass, entry) if virtual else []
    if not p:
        register(hass, entry, "sensor", [rate, *extra], async_add_entities)
        return
    runtime = entry.runtime_data
    live = not p.get("end")
    scheme = p.get("scheme", "none")
    pv_meters = [p["pv_meter"], p["export_meter"]] if live and not virtual and scheme != "none" else []
    nodes = tree(meter, p.get("submeters", "")) if live else {}
    metrics = {"consumption": Metric(entry, "consumption", "kWh"),
               "total": Metric(entry, "total", "EUR")}
    if live and p.get("zone"):
        for key in ("normal_kwh", "reduced_kwh"):
            metrics[key] = Metric(entry, key, "kWh")
        if p["level"] != "supply":
            for key in LOW_GRID:
                metrics[key] = Metric(entry, key, "EUR")
    if not live:
        metrics["energy_cost"] = Metric(entry, "energy_cost", "EUR")
        if p.get("reconcile"):
            for key in (*MOVEMENTS, "payable"):
                metrics[key] = Metric(entry, key, "EUR")
            if p.get("advance_net"):
                metrics["advance_vat"] = Metric(entry, "advance_vat", "EUR")
            if p.get("actual_payable"):
                metrics["payable_difference"] = Metric(entry, "payable_difference", "EUR")
        if p.get("grid_round") == "combined":
            metrics["grid_rounding"] = Metric(entry, "grid_rounding", "EUR")
        if p.get("misc"):
            metrics["misc"] = Metric(entry, "misc", "EUR")
        if p["level"] != "supply" and number(p.get("low_kwh") or 0):
            for key in LOW_GRID:
                metrics[key] = Metric(entry, key, "EUR")
    if scheme != "none":
        for key in ("grid_import", "grid_export", "production", "self_consumption",
                    "site_consumption", "billable_energy"):
            metrics[key] = Metric(entry, key, "kWh")
        if scheme == "net_metering":
            for key in ("credit_kwh", "credit_used", "period_surplus"):
                metrics[key] = Metric(entry, key, "kWh")
        if scheme == "net_billing":
            for key in ("export_value", "net_cost"):
                metrics[key] = Metric(entry, key, "EUR")
    if supported(p) and p.get("battery"):
        for key in ("battery_charge", "battery_discharge"):
            metrics[key] = Metric(entry, key, "kWh")
        pv_meters.extend(p["battery"][k] for k in ("power", "charge", "discharge") if k in p["battery"])
    if supported(p):
        for key in ("grid_import", "grid_export", "production", "billable_energy", "credit_kwh"):
            if key != "credit_kwh" or scheme == "net_metering":
                metrics["forecast_" + key] = Metric(entry, "forecast_" + key, "kWh")
        metrics["forecast_quality"] = Metric(entry, "forecast_quality", None)
    if p.get("windows"):
        metrics["free_energy"] = Metric(entry, "free_energy", "kWh")
        if live:
            metrics["current_price"] = Metric(entry, "current_price", "EUR/kWh")
            metrics["next_hour_price"] = Metric(entry, "next_hour_price", "EUR/kWh")
    for level, keys in GROUPS.items():
        metrics.update({key: Metric(entry, key, "EUR") for key in keys.split()})
        if level == p["level"]:
            break

    if p.get("actual"):
        metrics["difference"] = Metric(entry, "difference", "EUR")

    if live:
        if enabled(p):
            metrics["rate_status"] = Metric(entry, "rate_status", None)
        metrics["history_days"] = Metric(entry, "history_days", "d")
        metrics["data_quality"] = Metric(entry, "data_quality", None)
        for unit, names in (
            ("kWh", "energy_today energy_yesterday energy_week energy_month energy_previous_month energy_year forecast_month_energy forecast_bill_energy"),
            ("EUR", "month_cost forecast_month_cost forecast_bill budget_remaining"),
            ("%", "budget_usage"),
        ):
            for key in names.split():
                if key.startswith("budget_") and not runtime["data"].get("budget"):
                    continue
                metrics[key] = Metric(entry, key, unit)
        if nodes:
            for name in ["unallocated", *(key.split(".", 1)[1] for key in nodes)]:
                for prefix, unit in (("part_", "kWh"), ("cost_", "EUR")):
                    metrics[prefix + name] = Metric(entry, prefix + name, unit)

    @callback
    def refresh(event=None):
        runtime["recent"] = {}
        runtime["missing_boundaries"] = {}
        values = {}
        runtime["cycle"] = {}
        runtime["rate"] = None
        reason = allocation_issue = None
        runtime["budget_exceeded"] = runtime["budget_at_risk"] = None
        try:
            if live:
                allocation_issue = update(hass, entry, dt_util.now(), nodes, values)
            else:
                usage = number(p["closing"]) - number(p["opening"])
                if p.get("unit") == "Wh":
                    usage /= 1000
                values = settle(p, usage, date.fromisoformat(p["end"]), None, {}, None)
                values["consumption"] = usage
            if p.get("actual"):
                values["difference"] = values["total"] - signed(p["actual"])
        except ValueError as err:
            values.clear()
            reason = str(err)
            if live and supported(p):
                if "solar_cycle" in runtime["data"]:
                    runtime["data"]["solar_cycle"]["gap"] = True
                values["forecast_quality"] = ("missing_boundary" if reason.startswith("Missing midnight")
                                              else "check_meters")
            if live and enabled(p) and reason.startswith("Missing midnight"):
                values["rate_status"] = "missing_boundary"
            if live and enabled(p) and "cycle_state" in runtime["data"]:
                runtime["data"]["cycle_state"]["gap"] = True
            if live and p.get("zone"):
                runtime["quality"] = ("check_reduced_readings"
                                      if runtime["data"].get("dual", {}).get("gap")
                                      else "unavailable_data")
        if live:
            if supported(p):
                metrics["forecast_quality"]._attr_extra_state_attributes = dict(runtime["cycle"])
            if reason or not values:
                runtime["data"].setdefault("log", {})["gap"] = True
            values["data_quality"] = ("reset" if runtime["data"].get("log", {}).get("reset")
                                      else runtime["quality"] if reason and p.get("zone")
                                      else "unavailable_data" if reason
                                      else "submeter_issue" if allocation_issue
                                      else runtime.get("quality"))
            if enabled(p):
                rate.set_value(runtime["rate"])
                bills = runtime["data"].get("bills", [])
                last = bills[-1] if bills else {}
                actual = last.get("actual")
                amount = last.get("charges", {}).get("net_cost", last.get("charges", {}).get("total"))
                metrics["rate_status"]._attr_extra_state_attributes = {
                    "previous_credit_out": last.get("credit_out"), "retained_bills": len(bills), "previous_total": amount, "actual": actual,
                    "difference": str(Decimal(amount)-Decimal(actual)) if amount and actual else None,
                    **runtime["cycle"]}
            missing = [key for key in ("energy_today", "energy_yesterday", "energy_week",
                       "energy_month", "energy_previous_month", "energy_year") if key not in values]
            metrics["history_days"]._attr_extra_state_attributes = {
                "daily_kwh": runtime["recent"], "missing_periods": missing,
                "missing_boundaries": runtime["missing_boundaries"],
                "history_status": "check_meter" if reason or not runtime["missing_boundaries"] and missing else
                    "waiting_for_boundaries" if missing else "ready",
                "last_issue": reason,
            }
            month = runtime["cycle"].get("price_month")
            if month:
                prior = runtime.setdefault("control_month", month)
                if prior != month:
                    runtime["control_month"] = month
                    if payment_enabled(p, prior) != payment_enabled(p, month):
                        hass.config_entries.async_schedule_reload(entry.entry_id)
            if p.get("windows"):
                now = dt_util.now()
                rules = windows(p["windows"])
                for key, instant in (("current_price", now),
                                     ("next_hour_price", dt_util.as_local(dt_util.utcnow().replace(
                                         minute=0, second=0, microsecond=0) + timedelta(hours=1)))):
                    idx = slot(rules, instant)
                    values[key] = rules[idx][3] if idx >= 0 else number(p["rate"])
                runtime["free_energy_now"] = values["current_price"] == 0
            new_checkpoint = False
            if p.get("settlement_alert"):
                credit = values.get("credit_kwh")
                action, days = reminder(p, runtime["data"], dt_util.now(ATHENS), credit)
                if action == "dismiss" and runtime.get("alert_visible", True):
                    persistent_notification.async_dismiss(hass, notification_id)
                    runtime["alert_visible"] = False
                elif action == "notify":
                    final = p["settlement_date"]
                    title, message = content(entry.title, final, days, credit, p["alert_language"])
                    persistent_notification.async_create(hass, message, title, notification_id)
                    mark_sent(runtime["data"], final, days)
                    if p.get("alert_phones"):
                        # Do not expose a user-defined supply name on the lock screen.
                        _, body = content("EnergyCost", final, days, credit, p["alert_language"])
                        for target in set(p["alert_phones"]):
                            hass.async_create_task(send_push(hass.services, target, title, body))
                    runtime["alert_visible"] = True
                    new_checkpoint = True
            if enabled(p) and runtime["cycle"]:
                checkpoint = (runtime["cycle"]["period_start"], runtime["cycle"]["price_month"])
                if checkpoint != runtime.get("checkpoint"):
                    runtime["checkpoint"] = checkpoint
                    new_checkpoint = True
            if not runtime.get("pending") or new_checkpoint:
                runtime["pending"] = True

                def snapshot():
                    runtime["pending"] = False
                    return runtime["data"]

                runtime["store"].async_delay_save(snapshot, 1 if new_checkpoint else 30)
            payment = runtime.get("payment")
            if payment and payment.hass and payment.entity_id:
                status = (payment.available, payment.is_on)
                if runtime.get("last_payment") != status:
                    runtime["last_payment"] = status
                    payment.async_write_ha_state()
            for flag in runtime["flags"].values():
                if flag.hass and flag.entity_id:
                    flag.async_write_ha_state()
        metrics["total"]._attr_extra_state_attributes = {
            "reduced_source": p.get("zone"),
            "allocation_issue": allocation_issue, "contract_end": p.get("valid_until") or None,
            "scheme": scheme, "period_start": p["start"], "level": p["level"], "issue": reason,
            "period_end": p.get("end") or dt_util.now().date().isoformat(),
            "rate_changes": len((p.get("changes") or "").strip().splitlines()),
            **runtime["cycle"],
            "statement_kind": p.get("kind"), "estimated": True, "meter": meter,
        }
        for key, entity in metrics.items():
            entity.set_value(values.get(key))

    runtime["refresh"] = refresh
    refresh()
    register(hass, entry, "sensor", [rate, *extra, *metrics.values()], async_add_entities)
    watched = [*nodes, *pv_meters] if virtual else [meter, *nodes, *pv_meters]
    if p.get("zone") == "meter":
        watched.append(p["zone_meter"])
    if watched:
        entry.async_on_unload(async_track_state_change_event(hass, watched, refresh))
    entry.async_on_unload(async_track_time_change(hass, refresh, hour=0, minute=0, second=0))
    if live:
        entry.async_on_unload(async_track_time_interval(hass, refresh, timedelta(seconds=30 if "power" in p.get("battery", {}) else 60 if p.get("windows") else 300)))


class Metric(SensorEntity):
    _attr_should_poll = False

    def __init__(self, entry, key, unit):
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = f"{entry.title} {key.replace('_', ' ').capitalize()}"
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = "mdi:lightning-bolt" if unit == "kWh" else "mdi:currency-eur"
        if key == "forecast_quality":
            self._attr_icon = "mdi:chart-line"
        if unit == "kWh" and key.startswith("forecast_"):
            self._attr_suggested_display_precision = 2

    @callback
    def set_value(self, value):
        attributes = getattr(self, "_attr_extra_state_attributes", None)
        if (hasattr(self, "_last_value") and self._last_value == (value, attributes)):
            return
        self._last_value = (value, attributes)
        self._attr_available = value is not None
        self._attr_native_value = value
        if self.hass and self.entity_id:
            self.async_write_ha_state()


def virtual_meters(hass, entry):
    """Sample on each source change, with a heartbeat for steady power."""
    runtime = entry.runtime_data
    sources = (entry.data["meter"], entry.data["solar_power"])
    meters = {}
    for key in ("import_power", "export_power", "import", "export", "pv"):
        power = key.endswith("_power")
        entity = Metric(entry, "virtual_" + key, "W" if power else "kWh")
        entity._attr_device_class = "power" if power else "energy"
        entity._attr_state_class = "measurement" if power else "total_increasing"
        entity._attr_icon = "mdi:lightning-bolt"
        meters[key] = entity

    @callback
    def tick(event=None):
        now = monotonic()
        try:
            load, solar = (watts(hass.states.get(source)) for source in sources)
        except ValueError:
            load = solar = None
        flows = sample(runtime, now, load, solar)
        for index, key in enumerate(("import_power", "export_power")):
            meters[key].set_value(flows[index] if flows else None)
        valid = flows is not None
        if runtime.get("valid_power") == valid and now - runtime["published"] < 14.9:
            return
        runtime.update(valid_power=valid, published=now)
        for key in ("import", "export", "pv"):
            meters[key]._attr_extra_state_attributes = {
                "estimated": True, "source_gap": runtime["data"]["virtual"].get("gap", False)}
            meters[key].set_value(register_kwh(runtime, key) if valid else None)
        if entry.options and not entry.options.get("end"):
            if "refresh" in runtime:
                runtime["refresh"]()
        else:
            runtime["store"].async_delay_save(lambda: runtime["data"], 10)

    tick()
    entry.async_on_unload(async_track_state_change_event(hass, sources, tick))
    entry.async_on_unload(async_track_time_interval(hass, tick, timedelta(seconds=15)))
    return list(meters.values())
