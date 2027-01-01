"""Local single-rate supply setup."""
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.util import dt as dt_util
from .billing import DATES, GRID, LEVELS, OTHER, PRICES, number, profiles, validate
from .billing import ChangeError, LOW_GRID, STATEMENT, charge_values, plan_labels, signed
from .settlement import settle
from .tracking import tree
from .presets import load_catalog, matches, preset
from .cycles import KEYS, closing_day, enabled, next_cycle, prices, revise, shift
from .solar_cycles import correct, supported
from .battery import read as battery_read
from .reminders import DEFAULT_DAYS, eligible, parse_days, mobile_targets
from .dual import ATHENS
from .solar import windows
from .virtual import watts, register_kwh
from homeassistant.helpers.selector import DateSelector, TextSelector, TextSelectorConfig, SelectSelector, SelectSelectorConfig
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.selector import EntitySelector, EntitySelectorConfig

class EnergyCostFlow(config_entries.ConfigFlow, domain="energycost"):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                if "rate" in user_input:
                    number(Decimal(str(user_input["rate"])))
            except ValueError:
                errors["rate"] = "invalid_rate"
            if not errors and user_input.get("virtual"):
                if user_input.get("meter"):
                    errors["meter"] = "choose_one"
                else:
                    self.supply = {k: user_input[k] for k in ("name", "rate") if k in user_input}
                    return await self.async_step_power()
            meter = user_input.get("meter")
            state = self.hass.states.get(meter) if meter else None
            if (not errors and state and state.attributes.get("device_class") == "energy"
                    and state.attributes.get("state_class") in ("total_increasing", "total")
                    and state.attributes.get("unit_of_measurement") in ("Wh", "kWh")):
                self._async_abort_entries_match({"meter": meter})
                return self.async_create_entry(title=user_input["name"], data=user_input)
            if not errors:
                errors["meter"] = "invalid_meter"
        return self.async_show_form(step_id="user", errors=errors, data_schema=vol.Schema({
            vol.Required("name", default="EnergyCost"): vol.All(str, vol.Length(min=1)),
            vol.Optional("virtual", default=False): bool,
            vol.Optional("meter"): EntitySelector(EntitySelectorConfig(
                filter={"domain": "sensor", "device_class": "energy"})),
            vol.Optional("rate"): vol.All(vol.Coerce(float), vol.Range(min=0)),
        }))

    async def async_step_power(self, user_input=None):
        errors = {}
        if user_input is not None:
            load, solar = user_input["load"], user_input["solar"]
            for field, key in (("load", load), ("solar", solar)):
                try:
                    watts(self.hass.states.get(key))
                except ValueError:
                    errors[field] = "invalid_power"
            if solar == load:
                errors["solar"] = "same_power"
            if not user_input["confirmed"]:
                errors["confirmed"] = "confirm_load"
            if not errors:
                self._async_abort_entries_match({"meter": load})
                return self.async_create_entry(title=self.supply["name"],
                    data={**self.supply, "meter": load, "solar_power": solar})
        selector = EntitySelector(EntitySelectorConfig(
            filter={"domain": "sensor", "device_class": "power"}))
        return self.async_show_form(step_id="power", errors=errors, data_schema=vol.Schema({
            vol.Required("load"): selector, vol.Required("solar"): selector,
            vol.Required("confirmed", default=False): bool,
        }))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return BillingOptions()


GROUPS = {
    "extras": "scheme timed".split(),
    "timing": "cycle_day cycle_end forecast retention fallback".split(),
    "children": "submeters allocation".split(),
    "tiers": "mode basis threshold upper_rate".split(),
    "terms": "discount service valid_from valid_until free_until discount_until discount_kwh".split(),
    "late": "paid late_rate late_upper_rate late_fixed late_reduced_rate".split(),
}


def grouped(spec, data, names):
    """Use native HA sections while keeping existing entry options flat."""
    for name in names:
        fields = {k: spec.pop(k) for k in list(spec) if str(k) in GROUPS[name]}
        if not fields:
            continue
        show = {
            "extras": data.get("scheme", "none") != "none" or data.get("timed"),
            "timing": data.get("cycle") == "custom",
            "children": data.get("submeters"),
            "tiers": data.get("mode", "flat") != "flat",
            "terms": any(data.get(k) not in (None, "", "0", "0.0") for k in GROUPS["terms"]),
            "late": data.get("late"),
        }[name]
        spec[vol.Required(name)] = section(vol.Schema(fields), {"collapsed": not bool(show)})
    return vol.Schema(spec)


def unpack(values):
    if values is None:
        return None
    data = dict(values)
    for name in GROUPS:
        if name in data:
            data.update(data.pop(name))
    return data


def form(fields, data, choices=None):
    spec = {}
    for key in fields:
        validator = vol.In(choices[key]) if choices and key in choices else str
        if key in ("basis", "cycle", "fallback"):
            spec[vol.Optional(key, default=data.get(key) or choices[key][0])] = validator
        elif key == "zone":
            spec[vol.Optional(key, default=data.get(key) or "off")] = validator
        elif key in ("reconcile", "timed", "guided", "monthly"):
            spec[vol.Optional(key, default=data.get(key, False))] = bool
        elif key in ("start", "end"):
            spec[vol.Required(key, **({"default": data[key]} if data.get(key) else {}))] = DateSelector()
        elif key in ("opening", "closing"):
            spec[vol.Required(key, description={"suggested_value": data.get(key, "")})] = str
        elif key == "submeters":
            spec[vol.Optional(key, description={"suggested_value": data.get(key, "")})] = TextSelector(TextSelectorConfig(multiline=True))
        elif key in DATES or key in ("billing_day", "cycle_end", "discount_kwh", "provider", "plan", "end", "closing", "actual"):
            spec[vol.Optional(key, description={"suggested_value": data.get(key, "")})] = str
        elif data.get(key) == "" and key in PRICES + GRID + OTHER:
            spec[vol.Required(key)] = validator
        else:
            spec[vol.Required(key, default=data.get(key, "0"))] = validator
    return grouped(spec, data, ("extras", "timing", "children", "tiers", "terms"))


class BillingOptions(config_entries.OptionsFlow):
    """Copy the selected CSV row so later edits never rewrite the active contract."""

    async def async_step_init(self, user_input=None):
        entry = self.config_entry
        user_input = unpack(user_input)
        if user_input is None:
            self.data = {"level": "supply", "mode": "flat", "rate": format(Decimal(str(entry.data["rate"])), "f") if "rate" in entry.data else "",
                         "source": "manual", "start": dt_util.now().date().isoformat(),
                         **entry.options}
            self.data.update(period="closed" if self.data.get("end") else "live",
                             scheme=self.data.get("scheme", "none"), timed=bool(self.data.get("windows")))
            if entry.data.get("solar_power"):
                self.data.setdefault("opening", "0")
                if not entry.options:
                    self.data["scheme"] = "net_metering"
            self.data.setdefault("forecast", "average")
            self.data.setdefault("cycle", "manual" if entry.options else "calendar")
            self.data.setdefault("cycle_day", "1")
            self.data.setdefault("retention", "6")
            self.data.setdefault("allocation", "variable")
            self.history = list(self.data.pop("tariff_history", []))
            self.data["provider"], self.data["plan"] = plan_labels(self.data)
            self.previous = self._snapshot(self.data) if entry.options else None
            meter = self.hass.states.get(entry.data["meter"])
            self.unit = "kWh" if entry.data.get("solar_power") else (
                meter.attributes.get("unit_of_measurement") if meter else None)
            try:
                self.rows = await self.hass.async_add_executor_job(
                    profiles, Path(self.hass.config.path("energycost.csv")))
            except (OSError, ValueError, csv.Error):
                self.rows = {}
                self.warning = "invalid_csv"
            else:
                self.warning = None
            self.plans = {}
            self.quick = False
            self.selected = None
            try:
                self.plans = await self.hass.async_add_executor_job(load_catalog)
            except (OSError, KeyError, TypeError, ValueError):
                self.warning = "invalid_catalog"
            if entry.options:
                actions = ["edit"]
                if not entry.options.get("end"):
                    if entry.options.get("monthly") and enabled(entry.options):
                        actions.append("monthly")
                    if entry.options.get("level") in ("regulated","full"):
                        actions.append("charges")
                    actions.append("meters")
                    if supported(entry.options) and not entry.data.get("solar_power"):
                        actions.append("battery")
                    if eligible(entry.options):
                        actions.append("settlement_alert")
                    if (entry.options.get("scheme") == "net_metering" and enabled(entry.options)
                            and entry.runtime_data["data"].get("solar_cycle")):
                        actions.append("solar_credit")
                if entry.runtime_data["data"].get("bills"):
                    actions.append("history")
                return self.async_show_menu(step_id="init", menu_options=actions)
        return await self.async_step_edit(user_input)

    async def async_step_edit(self, user_input=None):
        user_input = unpack(user_input)
        if user_input is not None:
            user_input.setdefault("scheme", self.data["scheme"])
            if (self.config_entry.data.get("solar_power") and user_input["period"] == "live"
                    and (user_input["scheme"] == "none" or user_input.get("timed"))):
                self.warning = "virtual_scheme"
            elif (user_input["source"] == "builtin:plans" and
                    (user_input.get("timed") or user_input["scheme"] != "none")):
                self.warning = "catalog_special"
            elif user_input.get("timed") and user_input["scheme"] == "net_metering":
                self.warning = "invalid_special"
            else:
                self.data.update(user_input)
                self.data["timed"] = user_input.get("timed", False)
                self.data["advanced"] = "advanced" if self.data["timed"] or self.data["scheme"] != "none" else "standard"
                if self.data["source"] == "builtin:plans":
                    return await self.async_step_catalog()
                return await self._period(None)
        actions = ["live", "closed"]
        labels = {"manual": "Manual / Current"}
        if self.plans:
            labels["builtin:plans"] = "Local catalog"
        labels.update({k: f"{v['provider']} {v['plan']} ({k})" for k, v in self.rows.items()})
        for i, record in enumerate(self.history):
            labels[f"history:{i}"] = (f"#{i+1} {record['contract_name']} "
                                       f"{record['valid_from']} – {record['valid_until']} "
                                       f"({record['rate']} €/kWh)")
        return self.async_show_form(step_id="edit", errors={"base": self.warning} if self.warning else {},
            data_schema=form(["period", "source", "level", "scheme", "timed"],
                {**self.data, "source": "manual", **(user_input or {})},
                {"period": actions, "source": labels, "level": list(LEVELS),
                 "scheme": ["none", "pv", "net_metering", "net_billing"]}))

    async def async_step_catalog(self, user_input=None):
        errors = {}
        if user_input is not None:
            self.available = matches(self.plans, **user_input)
            if self.available:
                return await self.async_step_product()
            errors["base"] = "no_matches"
        providers = sorted({v["provider"] for v in self.plans.values()})
        colors = sorted({v["color"] for v in self.plans.values()})
        return self.async_show_form(step_id="catalog", errors=errors, data_schema=vol.Schema({
            vol.Required("customer", default="residential"): vol.In(["residential", "business"]),
            vol.Required("provider", default="*"): vol.In({"*": "All", **{v:v for v in providers}}),
            vol.Required("color", default="*"): vol.In({"*": "All", **{v:v for v in colors}}),
        }))

    async def async_step_product(self, user_input=None):
        if user_input is not None:
            self.selected = self.available[user_input["product"]]
            return await self.async_step_confirm_plan()
        labels = {key: " · ".join(filter(None, (v["provider"], v["product"], v["color"],
                  v["month"], v["variant"]))) for key, v in self.available.items()}
        return self.async_show_form(step_id="product", data_schema=vol.Schema({
            vol.Required("product"): vol.In(labels)}))

    async def async_step_confirm_plan(self, user_input=None):
        item = self.selected
        if user_input is not None:
            if not user_input["confirm"]:
                return await self.async_step_product()
            if self.data["period"] == "live":
                self.data["monthly"] = bool(item["month"])
            return await self._period(None)
        return self.async_show_form(step_id="confirm_plan", description_placeholders={
            "name": f'{item["provider"]} {item["product"]}',
            "month": " · ".join(filter(None, (item["month"], item["variant"]))), "source": item["source"],
            "rate": item["rate"], "reduced": item["reduced_rate"], "fixed": item["fixed"],
            "tier": f'{item["mode"]} · {item["threshold"]} kWh · {item["upper_rate"]} €/kWh'
                    if item["mode"] != "flat" else "flat"},
            data_schema=vol.Schema({vol.Required("confirm", default=False): bool}))

    async def async_step_charges(self, user_input=None):
        self.quick = True
        self.guided = False
        return await self.async_step_grid(user_input)

    async def async_step_meters(self, user_input=None):
        entry = self.config_entry
        main = entry.data["meter"]
        self.nodes = tree(main, entry.options.get("submeters", ""))
        if user_input is not None:
            self.child_id = user_input["child"]
            return await self.async_step_child()
        options = {"add": "+", **{k: k for k in self.nodes}}
        return self.async_show_form(step_id="meters", description_placeholders={"main":main},
            data_schema=vol.Schema({vol.Required("child", default="add"): vol.In(options)}))

    async def async_step_child(self, user_input=None):
        entry = self.config_entry
        p = entry.options
        main = entry.data["meter"]
        state = entry.runtime_data["data"].get("cycle_state", {}) if enabled(p) else {}
        start = state.get("start", p["start"])
        editing = self.child_id != "add"
        parent, initial = self.nodes.get(self.child_id, (main, None))
        fields = {}
        if not editing:
            fields[vol.Required("meter")] = EntitySelector(EntitySelectorConfig(
                filter={"domain":"sensor", "device_class":"energy"}))
        else:
            fields[vol.Optional("remove", default=False)] = bool
        choices = {main: main, **{k:k for k in self.nodes if k != self.child_id}}
        fields[vol.Required("parent", default=parent)] = vol.In(choices)
        history = entry.runtime_data["data"].get("children", {}).get(self.child_id, {})
        value = history.get("opening", initial) if history.get("period") == start else initial
        hint = {"suggested_value": str(value)} if value is not None else {}
        fields[vol.Optional("initial", description=hint)] = str
        fields[vol.Required("allocation", default=p.get("allocation", "variable"))] = vol.In(
            ["variable", "supply", "full"])
        errors = {}
        if user_input is not None:
            nodes = self.nodes.copy()
            key = self.child_id if editing else user_input["meter"]
            try:
                if user_input.get("remove"):
                    del nodes[key]
                else:
                    sensor = self.hass.states.get(key)
                    if (not sensor or sensor.attributes.get("device_class") != "energy"
                            or sensor.attributes.get("state_class") not in ("total", "total_increasing")
                            or sensor.attributes.get("unit_of_measurement") not in ("Wh","kWh")
                            or key in (main, p.get("zone_meter"), p.get("pv_meter"),
                                       p.get("export_meter"), "sensor.unallocated")
                            or (not editing and key in nodes)):
                        raise ValueError
                    opening = number(user_input.get("initial", ""))
                    if opening > number(sensor.state)/(1000 if sensor.attributes["unit_of_measurement"]=="Wh" else 1):
                        raise ValueError
                    nodes[key] = (user_input["parent"], opening)
                spec = "\n".join(f"{k};{'main' if par==main else par};{num:f}" for k,(par,num) in nodes.items())
                tree(main, spec)
            except ValueError:
                errors["base"] = "invalid_child"
            else:
                if (user_input.get("remove") or not editing or history.get("missing")
                        or history.get("reset") or opening != Decimal(str(value))):
                    entry.runtime_data["data"].get("children", {}).pop(key, None)
                return self.async_create_entry(title="", data={**p, "submeters":spec,
                    "allocation":user_input["allocation"]})
        return self.async_show_form(step_id="child", errors=errors, data_schema=vol.Schema(fields),
            description_placeholders={"start":start, "meter":self.child_id if editing else "+"})

    async def async_step_monthly(self, user_input=None):
        today = dt_util.now().date()
        months = [today.isoformat()[:7], shift(today, 1).isoformat()[:7]]
        state = self.config_entry.runtime_data["data"].get("cycle_state", {})
        months += sorted({r["start"][:7] for r in state.get("rows", [])} - set(months))
        self.revisions = {}
        for item in self.config_entry.runtime_data["data"].get("bills", []):
            if "contract" in item:
                for r in item["rows"]:
                    name = f'{r["start"][:7]} ({item["start"]} – {item["end"]})'
                    self.revisions[name] = (item, r)
        months.extend(self.revisions)
        if user_input is None:
            return self.async_show_form(step_id="monthly", data_schema=vol.Schema({
                vol.Required("month", default=months[0]): vol.In(months)}))
        selection = user_input["month"]
        self.revision = self.revisions.get(selection)
        self.month = selection[:7]
        return await self.async_step_rates()

    async def async_step_rates(self, user_input=None):
        p = self.config_entry.options
        user_input = unpack(user_input)
        day = date.fromisoformat(self.month+"-01")
        if self.revision:
            item, base = self.revision
            p = item["contract"]
        else:
            state = self.config_entry.runtime_data["data"].get("cycle_state", {})
            base = prices(p, day, state.get("payment"))
            if base.get("late"):
                base["paid"] = state.get("payment", {}).get(self.month, base["paid"])
        keys = ["rate", "fixed"]
        if p.get("zone"):
            keys.append("reduced_rate")
        if p["mode"] != "flat":
            keys.extend(["upper_rate", "threshold"])
        values = base if self.revision else {**base, **base.get("ontime", {})}
        schema = {vol.Required(k, description={"suggested_value": values[k]}): str for k in keys}
        if not self.revision:
            schema[vol.Optional("paid", default=base.get("paid", True))] = bool
            for key in keys:
                if key != "threshold":
                    hint = {"suggested_value": base.get("late", {}).get(key, "")}
                    schema[vol.Optional("late_"+key, description=hint)] = str
        schema[vol.Required("confirm", default=False)] = bool
        errors = {}
        if user_input is not None:
            try:
                if not user_input["confirm"]:
                    raise ValueError
                rate = {k: format(number(user_input.get(k, base[k])), "f") for k in KEYS}
                validate(charge_values({**p, **rate}, p["level"]))
                alternate = [k for k in keys if k != "threshold"]
                if any(user_input.get("late_"+k) for k in alternate):
                    late = {k: format(number(user_input.get("late_"+k, "")), "f") for k in alternate}
                    validate(charge_values({**p, **rate, **late}, p["level"]))
                    paid = user_input.get("paid", True)
                    rate.update(paid=paid, ontime={k: rate[k] for k in alternate}, late=late)
                    if not paid:
                        rate.update(late)
                if self.revision:
                    if item not in self.config_entry.runtime_data["data"]["bills"]:
                        raise ValueError
                    revise(item, self.month, rate)
                    await self.config_entry.runtime_data["store"].async_save(self.config_entry.runtime_data["data"])
                    self.config_entry.runtime_data["refresh"]()
                    return self.async_create_entry(title="", data=dict(self.config_entry.options))
                if p.get("valid_until") and day.isoformat() > p["valid_until"]:
                    raise ValueError
            except ValueError:
                errors["base"] = "invalid_tariff"
            else:
                runtime = self.config_entry.runtime_data
                payment = runtime["data"].get("cycle_state", {}).get("payment", {})
                if self.month in payment:
                    del payment[self.month]
                    if p.get("schedule", {}).get(self.month) == rate:
                        runtime["refresh"]()
                        await runtime["store"].async_save(runtime["data"])
                schedule = dict(p.get("schedule", {}))
                schedule[self.month] = rate
                keep = shift(dt_util.now().date(), -max(3, int(p["retention"]))).isoformat()[:7]
                latest = max((key for key in schedule if key < keep), default=None)
                schedule = {k: v for k, v in schedule.items() if k >= keep or k == latest}
                return self.async_create_entry(title="", data={**p, "schedule": schedule})
        return self.async_show_form(step_id="rates", data_schema=grouped(schema, base, ("late",)),
            description_placeholders={"month": self.month if not self.revision else f"{self.month} · {item['start']} – {item['end']}"}, errors=errors)

    async def async_step_battery(self, user_input=None):
        entry = self.config_entry
        if entry.data.get("solar_power") or not supported(entry.options):
            return self.async_abort(reason="invalid_battery")
        old = entry.options.get("battery", {})
        errors = {}
        if user_input is not None:
            if user_input["source"] == "off":
                return self.async_create_entry(title="", data={
                    k: v for k, v in entry.options.items() if k != "battery"})
            if user_input["point"] == "dc" and entry.options.get("yko_basis") == "site":
                errors["base"] = "battery_site"
            else:
                self.storage = dict(user_input)
                return await self.async_step_battery_meters()
        return self.async_show_form(step_id="battery", errors=errors, data_schema=vol.Schema({
            vol.Required("point", default=old.get("point", "ac")): vol.In(["ac", "dc"]),
            vol.Required("source", default=old.get("source", "off")): vol.In(["off", "energy", "power"]),
        }))

    async def async_step_battery_meters(self, user_input=None):
        entry = self.config_entry
        p = entry.options
        power = self.storage["source"] == "power"
        keys = ("power",) if power else ("charge", "discharge")
        period = entry.runtime_data["data"].get("solar_cycle", {}).get("start", p["start"])
        old = p.get("battery", {})
        errors = {}
        if user_input is not None:
            try:
                used = {entry.data["meter"], p["pv_meter"], p["export_meter"]}
                for key in keys:
                    meter = user_input[key]
                    if meter in used:
                        raise ValueError
                    used.add(meter)
                    value = battery_read(self.hass.states.get(meter), power)
                    if not power and value < number(user_input[key + "_start"]):
                        raise ValueError
                for field in ("charge_start", "discharge_start"):
                    number(user_input[field])
                if period != self.storage_period:
                    raise ValueError
            except ValueError:
                errors["base"] = "invalid_battery"
            else:
                config = {**self.storage, **user_input, "start": period}
                config["sample_from"] = dt_util.utcnow().isoformat()
                return self.async_create_entry(title="", data={**p, "battery": config})
        self.storage_period = period
        schema = {}
        for key in keys:
            hint = {"suggested_value": old[key]} if old.get(key) else {}
            schema[vol.Required(key, description=hint)] = EntitySelector(EntitySelectorConfig(
                filter={"domain": "sensor", "device_class": "power" if power else "energy"}))
        if power:
            schema[vol.Required("direction", default=old.get("direction", "charge"))] = vol.In(
                ["charge", "discharge"])
        for field in ("charge_start", "discharge_start"):
            hint = {"suggested_value": old[field]} if not power and old.get("start") == period and old.get(field) else {}
            schema[vol.Required(field, description=hint)] = str
        return self.async_show_form(step_id="battery_meters", errors=errors,
            description_placeholders={"start": period}, data_schema=vol.Schema(schema))

    async def async_step_settlement_alert(self, user_input=None):
        options = self.config_entry.options
        phones = mobile_targets(self.hass.services.async_services().get("notify", {}))
        final = options.get("settlement_date")
        errors = {}
        if user_input is not None:
            if not user_input["settlement_alert"]:
                return self.async_create_entry(title="", data={**options, "settlement_alert": False, "alert_phones": []})
            try:
                days = parse_days(user_input["alert_days"])
                minimum = number(user_input["alert_min"])
            except ValueError:
                errors["base"] = "invalid_alert"
            else:
                if not eligible(options) or not final or final < dt_util.now(ATHENS).date().isoformat():
                    errors["base"] = "missing_settlement"
                else:
                    selected = user_input.get("alert_phones", [])
                    if not set(selected).issubset(phones):
                        errors["base"] = "invalid_phone"
                    else:
                        return self.async_create_entry(title="", data={
                            **options, **user_input, "alert_phones": sorted(set(selected)),
                            "alert_days": days, "alert_min": format(minimum, "f")})
        defaults = {**options, "alert_days": ", ".join(map(str, options["alert_days"]))
                    if "alert_days" in options else DEFAULT_DAYS, **(user_input or {})}
        chosen = [key for key in defaults.get("alert_phones", []) if key in phones]
        mobile = {}
        if phones:
            mobile[vol.Optional("alert_phones", default=chosen)] = SelectSelector(
                SelectSelectorConfig(options=phones, multiple=True)
            )
        return self.async_show_form(step_id="settlement_alert", errors=errors,
            description_placeholders={"date": final or "—"}, data_schema=vol.Schema({
                vol.Required("settlement_alert", default=defaults.get("settlement_alert", False)): bool,
                vol.Required("alert_days", default=defaults["alert_days"]): str,
                vol.Required("alert_min", default=defaults.get("alert_min", "0")): str,
                vol.Required("alert_language", default=defaults.get("alert_language",
                    "el" if self.hass.config.language == "el" else "en")): vol.In(["el", "en"]),
                **mobile,
            }))

    async def async_step_solar_credit(self, user_input=None):
        runtime = self.config_entry.runtime_data
        state = runtime["data"]["solar_cycle"]
        errors = {}
        if user_input is None:
            self.credit_start = state["start"]
        else:
            try:
                correct(state, self.credit_start, user_input["credit"])
            except ValueError:
                errors["base"] = "invalid_credit"
            else:
                runtime["refresh"]()
                await runtime["store"].async_save(runtime["data"])
                return self.async_create_entry(title="", data=dict(self.config_entry.options))
        return self.async_show_form(step_id="solar_credit", errors=errors,
            description_placeholders={"start": self.credit_start},
            data_schema=vol.Schema({vol.Required("credit", default=state["credit"]): str}))

    async def async_step_history(self, user_input=None):
        data = self.config_entry.runtime_data["data"]
        items = data.get("bills", [])
        choices = {b["start"]: f'{b["start"]} – {b["end"]} · {b["charges"].get("net_cost", b["charges"].get("total", "—"))} €'
                   for b in reversed(items)}
        errors = {}
        if user_input is not None:
            try:
                item = next(b for b in reversed(items) if b["start"] == user_input["bill"])
                item["actual"] = format(signed(user_input["actual"]), "f")
            except (ValueError, StopIteration):
                errors["base"] = "invalid_period"
            else:
                await self.config_entry.runtime_data["store"].async_save(data)
                self.config_entry.runtime_data["refresh"]()
                return self.async_create_entry(title="", data=dict(self.config_entry.options))
        return self.async_show_form(step_id="history", errors=errors, data_schema=vol.Schema({
            vol.Required("bill"): vol.In(choices), vol.Required("actual"): str}))

    async def async_step_closed(self, user_input=None):
        return await self._period(user_input)

    async def async_step_live(self, user_input=None):
        return await self._period(user_input)

    async def _period(self, user_input):
        entry = self.config_entry
        user_input = unpack(user_input)
        step = self.data["period"]
        if user_input is not None and step == "live":
            # A collapsed optional section can be omitted on subsequent edits.
            user_input.setdefault("submeters", self.data.get("submeters", ""))
        solar = step == "live" and self.data["scheme"] != "none" and not self.data["timed"]
        fields = ["start", "opening"]
        if solar:
            fields.extend(["cycle", "billing_day", "retention"])
            if user_input is not None:
                user_input.setdefault("retention", self.data.get("retention", "6"))
        fields += (["end", "closing", "actual", "reconcile", "guided"] if step == "closed"
                   else ["cycle_end", "forecast", "submeters", "allocation"])
        if self.data["advanced"] == "advanced" and "guided" in fields:
            fields.remove("guided")
        if step == "live" and self.data["advanced"] == "standard":
            fields.extend(["zone", "cycle", "billing_day", "retention", "monthly", "fallback"])
            if self.data["cycle"] == "custom":
                fields.append("cycle_day")
        errors = {}
        if user_input is not None:
            try:
                if date.fromisoformat(user_input["start"]) > dt_util.now().date():
                    raise ValueError
                opening = number(user_input["opening"])
                closed = step == "closed"
                if closed != bool(user_input.get("closing")):
                    raise ValueError
                if closed and (not date.fromisoformat(user_input["start"]) <= date.fromisoformat(user_input["end"]) <= dt_util.now().date()
                               or number(user_input["closing"]) < opening):
                    raise ValueError
                if user_input.get("actual"):
                    signed(user_input["actual"])
                    if not closed:
                        raise ValueError
                state = self.hass.states.get(entry.data["meter"])
                unit = "kWh" if entry.data.get("solar_power") else (
                    state.attributes.get("unit_of_measurement") if state else None)
                if (not closed and entry.data.get("solar_power")
                        and opening > register_kwh(entry.runtime_data, "import")):
                    raise ValueError
                if unit not in ("Wh", "kWh"):
                    raise ValueError
                if not closed and (solar or self.data["advanced"] == "standard"):
                    try:
                        day = closing_day(user_input.get("billing_day"))
                        if day and user_input["cycle"] != "automatic":
                            raise ValueError
                    except ValueError:
                        errors["base"] = "invalid_billing_day"
                        raise
                    user_input["billing_day"] = day
                    if user_input["cycle"] == "automatic":
                        user_input["cycle"] = "calendar"
                    user_input.setdefault("cycle_day", "1")
                    cycle = user_input["cycle"]
                    if (not user_input["cycle_day"].isascii() or not user_input["cycle_day"].isdigit()
                            or not 1 <= int(user_input["cycle_day"]) <= 31
                            or not user_input["retention"].isascii() or not user_input["retention"].isdigit()
                            or not 1 <= int(user_input["retention"]) <= 60):
                        raise ValueError
                    if cycle != "manual":
                        user_input.pop("cycle_end", None)
                    if self.selected and bool(self.selected["month"]) != user_input.get("monthly", False):
                        errors["base"] = "catalog_cycle"
                        raise ValueError
                    if enabled(user_input):
                        start = date.fromisoformat(user_input["start"])
                        edge = next_cycle(user_input, start)
                        needs_month = not day or user_input.get("monthly")
                        if ((needs_month and shift(start, 1) <= dt_util.now().date())
                                or (edge and edge <= dt_util.now().date())):
                            old = entry.options
                            if not enabled(old) or day != old.get("billing_day", "") or any(
                                    user_input.get(k) != old.get(k) for k in
                                    ("start", "opening", "cycle", "cycle_day")):
                                errors["base"] = "cycle_start"
                                raise ValueError
                if user_input.get("cycle_end") and (closed or date.fromisoformat(user_input["cycle_end"]) < dt_util.now().date()):
                    raise ValueError
                for key in tree(entry.data["meter"], user_input.get("submeters", "")):
                    child = self.hass.states.get(key)
                    if (not child or child.attributes.get("device_class") != "energy"
                            or child.attributes.get("state_class") not in ("total", "total_increasing")
                            or child.attributes.get("unit_of_measurement") not in ("Wh", "kWh")
                            or key == "sensor.unallocated"
                            or key in (self.data.get("pv_meter"), self.data.get("export_meter"))):
                        raise ValueError
            except ValueError:
                errors.setdefault("base", "invalid_period")
            else:
                source = self.data["source"]
                if (any(self.data.get(k, "") != user_input.get(k, "") for k in ("start", "end"))
                        or source != "manual"):
                    self.data.update(export_kwh="", pv_kwh="", seed_kwh="")
                    self.data.pop("windows", None)
                    for key in (*STATEMENT, *LOW_GRID, "low_kwh", "discount_kwh"):
                        self.data.pop(key, None)
                for name in list(self.data):
                    if name == "zone" or name.startswith("zone_"):
                        del self.data[name]
                if closed or (not solar and self.data["advanced"] == "advanced"):
                    self.data.update(cycle="manual", monthly=False, billing_day="")
                if solar:
                    self.data["monthly"] = False
                if source != "manual":
                    self.data["basis"] = "period"
                if source != "manual" or not user_input.get("monthly") or user_input["start"] != self.data.get("start"):
                    self.data.pop("schedule", None)
                self.data.update(unit=unit, end="", closing="", actual="", cycle_end="", submeters="")
                self.data.update(user_input)
                if self.data.get("zone") == "off":
                    self.data.pop("zone")
                self.guided = closed and user_input.get("guided", False)
                self.data.pop("guided", None)
                self.data["reconcile"] = closed and (self.guided or user_input.get("reconcile", False))
                if source != "manual":
                    for k in list(self.data):
                        if k.startswith("catalog_"):
                            self.data.pop(k)
                if source == "builtin:plans":
                    self.data.update(preset(self.selected, self.data["start"], self.data.get("end"),
                                            bool(self.data.get("zone"))))
                    self.data["contract_name"] = self.data["provider"]+" "+self.data["plan"]
                    self.data.pop("discount_kwh", None)
                elif source.startswith("history:"):
                    record = self.history[int(source.split(":")[1])]
                    self.data.update(record)
                    self.data["provider"], self.data["plan"] = plan_labels(record)
                    self.data.pop("discount_kwh", None)
                elif source != "manual":
                    self.data.update(self.rows[source])
                    self.data["contract_name"] = " ".join((self.data["provider"], self.data["plan"]))
                    self.data.pop("discount_kwh", None)
                return await self.async_step_prices()
        display = {**self.data, **(user_input or {})}
        if display.get("cycle") == "calendar":
            display["cycle"] = "automatic"
        return self.async_show_form(step_id=step, errors=errors,
            description_placeholders={"unit": self.unit or "Wh/kWh"},
            data_schema=form(fields, display, {
                "cycle": ["automatic", "manual"] + (["custom"] if self.data["cycle"] == "custom" else []),
                "fallback": ["previous", "average", "unavailable"],
                "zone": ["off", "deddie", "meter"],
                "forecast": ["average", "rolling", "weighted"],
                "allocation": ["variable", "supply", "full"]}))

    @staticmethod
    def _snapshot(data):
        keys = ["provider", "plan", "contract_name", "mode", "basis", *PRICES, *DATES, *GRID, *OTHER]
        return {key: data.get(key, "") for key in keys}

    async def async_step_prices(self, user_input=None):
        fields = ["provider", "plan", "mode", "basis", *PRICES, *DATES, "discount_kwh"]
        if self.data["advanced"] == "advanced" or self.data.get("zone") or enabled(self.data):
            self.data["low_kwh"] = "0"
        elif self.data["level"] == "supply" or self.data.get("end"):
            fields.append("low_kwh")
        return self._step("prices", fields, unpack(user_input),
                          None if self.data["level"] == "supply" else "grid")

    async def async_step_grid(self, user_input=None):
        return self._step("grid", GRID, user_input,
                          "other" if self.data["level"] == "full" else None)

    async def async_step_other(self, user_input=None):
        return self._step("other", OTHER, user_input, None)

    def _step(self, step, fields, values, following):
        errors = {}
        if values is not None:
            candidate = {**self.data, **{k: values.get(k, "") for k in fields}}
            if not candidate.get("end") and candidate["level"] != "supply":
                candidate["low_kwh"] = "0"
            try:
                for key in PRICES + GRID + OTHER:
                    candidate.setdefault(key, "0")
                if step == "prices":
                    old = self.config_entry.options
                    if candidate.get("schedule") and any(candidate.get(k) != old.get(k)
                            for k in ("mode", "provider", "plan", "zone", "basis")):
                        candidate.pop("schedule")
                    if candidate.get("mode") == "flat":
                        candidate["basis"] = "period"
                    if (candidate.get("basis") == "calendar"
                            and (candidate["advanced"] == "advanced"
                                 or candidate["start"][:7] != (candidate.get("end") or dt_util.now().date().isoformat())[:7]
                                 and (candidate.get("end") or not enabled(self.config_entry.options)
                                      or candidate["start"] != self.config_entry.options.get("start")
                                      or candidate.get("billing_day") != self.config_entry.options.get("billing_day", "")))):
                        raise ValueError
                    if candidate.get("schedule") and any(candidate.get(k) != old.get(k) for k in KEYS):
                        errors["base"] = "use_monthly"
                        raise ValueError
                    if enabled(candidate) and (number(candidate.get("low_kwh") or 0)
                            or (candidate.get("monthly") and number(candidate["discount"]))):
                        errors["base"] = "cycle_conflict"
                        raise ValueError
                    candidate["contract_name"] = " ".join(
                        candidate[k].strip() for k in ("provider", "plan") if candidate[k].strip()
                    )
                scope = {"prices": "supply", "grid": "regulated", "other": "full"}[step]
                validate(charge_values(candidate, scope))
                if (self.guided or candidate["timed"]) and (candidate["mode"] != "flat" or number(candidate["discount"])):
                    raise ValueError
                for key in ("discount_kwh", "low_kwh"):
                    if candidate.get(key):
                        number(candidate[key])
                if candidate.get("end"):
                    usage = number(candidate["closing"]) - number(candidate["opening"])
                    if candidate["unit"] == "Wh":
                        usage /= 1000
                    if number(candidate.get("low_kwh") or 0) > usage:
                        raise ValueError
                if (number(candidate["discount"]) and candidate.get("discount_until")
                        and date.fromisoformat(candidate["start"]) <= date.fromisoformat(candidate["discount_until"])
                        < (date.fromisoformat(candidate["end"]) if candidate.get("end") else dt_util.now().date())
                        and not candidate.get("discount_kwh")):
                    raise ValueError
                if candidate.get("valid_from") and date.fromisoformat(candidate["start"]) < date.fromisoformat(candidate["valid_from"]):
                    raise ValueError
                end = date.fromisoformat(candidate["end"]) if candidate.get("end") else dt_util.now().date()
                if candidate.get("valid_until") and end > date.fromisoformat(candidate["valid_until"]):
                    raise ValueError
            except ValueError:
                errors.setdefault("base", "invalid_tariff")
            else:
                self.data = candidate
                if not following:
                    if self.quick:
                        return self.async_create_entry(title="", data={**self.config_entry.options,
                            **{k:candidate[k] for k in GRID+(OTHER if candidate["level"]=="full" else [])}})
                    if candidate.get("advanced") == "advanced":
                        return self._special(None)
                    candidate.update(scheme="none", windows="", export_meter="", pv_meter="")
                    return self._finish(candidate)
                return self._step(following, GRID if following == "grid" else OTHER, None, None)
        return self.async_show_form(step_id=step, errors=errors,
            data_schema=form(fields, {**self.data, **(values or {})}, {"basis": ["period", "days30", "calendar"], "mode": ["flat", "progressive", "threshold"]}))

    async def async_step_special(self, user_input=None):
        return self._special(user_input)

    async def async_step_virtual_special(self, user_input=None):
        return self._special(user_input)

    def _special(self, user_input):
        d = self.data
        keys = ["export_meter", "pv_meter", "export_kwh", "pv_kwh", "sell_rate",
                "credit", "windows", "seed_kwh"]
        schema = {}
        scheme = d["scheme"]
        virtual = self.config_entry.data.get("solar_power") and not d.get("end")
        if virtual:
            for key in ("export_kwh", "pv_kwh"):
                if not d.get(key):
                    d[key] = "0"
        automatic_credit = scheme == "net_metering" and not d.get("end") and enabled(d) and not d["timed"]
        if automatic_credit:
            schema[vol.Optional("carry_credit", default=d.get("carry_credit", True))] = bool
            hint = {"suggested_value": d["settlement_date"]} if d.get("settlement_date") else {}
            schema[vol.Optional("settlement_date", description=hint)] = DateSelector()
        if scheme == "net_metering":
            schema[vol.Required("yko_basis", default=d.get("yko_basis", "import"))] = vol.In(["import", "site"])
        for key in keys:
            if key in ("windows", "seed_kwh"):
                if not d["timed"]:
                    continue
            elif (scheme == "none" or (key == "credit" and scheme != "net_metering")
                  or (key == "sell_rate" and scheme != "net_billing")):
                continue
            validator = str
            if key.endswith("_meter"):
                if d.get("end") or virtual:
                    continue
                validator = EntitySelector(EntitySelectorConfig(
                    filter={"domain": "sensor", "device_class": "energy"}))
            if key == "windows":
                validator = TextSelector(TextSelectorConfig(multiline=True))
            hint = {"suggested_value": d[key]} if d.get(key) else {}
            field = vol.Optional if key == "credit" else vol.Required
            schema[field(key, description=hint)] = validator
        errors = {}
        if user_input is not None:
            p = {key: user_input.get(key, "").strip() for key in keys}
            p["yko_basis"] = user_input.get("yko_basis", "import")
            p["scheme"] = scheme
            p["carry_credit"] = user_input.get("carry_credit", True)
            p["settlement_date"] = user_input.get("settlement_date", "") if automatic_credit else ""
            try:
                if p["yko_basis"] == "site" and d.get("battery", {}).get("point") == "dc":
                    raise ValueError
                if p["settlement_date"] and p["settlement_date"] < dt_util.now().date().isoformat():
                    if p["settlement_date"] != self.config_entry.options.get("settlement_date"):
                        raise ValueError
                if scheme != "none":
                    used = {self.config_entry.data["meter"]}
                    for label in ("export", "pv"):
                        number(p[label + "_kwh"])
                        if d.get("end"):
                            continue
                        if virtual:
                            if number(p[label + "_kwh"]) > register_kwh(self.config_entry.runtime_data, label):
                                raise ValueError
                            p[label + "_meter"] = "virtual_" + label
                            continue
                        meter = p[label + "_meter"]
                        if meter in (d.get("battery", {}).get(k) for k in ("charge", "discharge")):
                            raise ValueError
                        state = self.hass.states.get(meter) if meter else None
                        if (not state or meter in used or state.attributes.get("unit_of_measurement")
                                not in ("Wh", "kWh") or state.attributes.get("state_class")
                                not in ("total", "total_increasing")):
                            raise ValueError
                        used.add(meter)
                    if d.get("end") and number(p["pv_kwh"]) < number(p["export_kwh"]):
                        raise ValueError
                    if scheme == "net_billing":
                        number(p["sell_rate"])
                    if scheme == "net_metering":
                        number(p["credit"] or 0)
                if scheme != "net_billing":
                    p["sell_rate"] = ""
                if scheme != "net_metering":
                    p["credit"] = ""
                if d["timed"] and not p["windows"]:
                    raise ValueError
                if p["windows"]:
                    rules = windows(p["windows"])
                    if (scheme == "net_metering" or d["mode"] != "flat"
                            or number(d["discount"]) or not rules):
                        raise ValueError
                    seed = number(p["seed_kwh"])
                    if sum(rule[4] for rule in rules) > seed:
                        raise ValueError
                    if d.get("end"):
                        usage = number(d["closing"]) - number(d["opening"])
                        if d["unit"] == "Wh":
                            usage /= 1000
                    else:
                        state = self.hass.states.get(self.config_entry.data["meter"])
                        usage = number(state.state if state else "") - number(d["opening"])
                        if d["unit"] == "Wh":
                            usage /= 1000
                    previous = self.config_entry.options
                    same = all({**d, **p}.get(k) == previous.get(k) for k in
                               ("windows", "seed_kwh", "start", "opening", "end"))
                    if usage != seed and (not same or d.get("end")):
                        raise ValueError
                if (scheme != "none" or p["windows"]) and number(d.get("low_kwh") or 0):
                    raise ValueError
            except ValueError:
                errors["base"] = "invalid_special"
            else:
                if not p["settlement_date"] or not p["carry_credit"]:
                    p["settlement_alert"] = False
                    p["alert_phones"] = []
                old = self.config_entry.options
                ledger = self.config_entry.runtime_data["data"].get("solar_cycle")
                if (ledger and not d.get("end") and enabled(old) and enabled(d)
                        and ledger["start"] != d["start"] and old.get("start") == d["start"]
                        and any(p[k] != old.get(k) for k in ("export_meter", "pv_meter", "export_kwh", "pv_kwh", "scheme"))):
                    errors["base"] = "cycle_start"
                elif automatic_credit and old.get("scheme") == scheme and enabled(old) and (
                        d["start"] == old["start"] and number(p.get("credit") or 0) != number(old.get("credit") or 0)):
                    errors["base"] = "use_credit"
                else:
                    d.update(p)
                    return self._finish(d)
        return self.async_show_form(step_id="virtual_special" if virtual else "special", data_schema=vol.Schema(schema), errors=errors)

    def _finish(self, candidate):
        if not supported(candidate):
            candidate.pop("battery", None)
        elif candidate.get("battery"):
            old = self.config_entry.options
            if any(candidate.get(k) != old.get(k) for k in ("start", "pv_meter", "export_meter")):
                candidate.pop("battery", None)
        if not eligible(candidate):
            candidate["settlement_alert"] = False
            candidate["alert_phones"] = []
        self.data = candidate
        if candidate.get("zone"):
            return self._dual(None)
        if self.guided:
            self.parts = []
            return self._segment(None)
        if candidate.get("reconcile") or (candidate["level"] != "supply" and number(candidate.get("low_kwh") or 0)):
            return self._statement(None)
        return self._save({k: v for k, v in candidate.items() if k not in (*STATEMENT, *LOW_GRID)})

    async def async_step_dual(self, user_input=None):
        return self._dual(user_input)

    def _dual(self, values):
        entry = self.config_entry
        p = self.data
        old = entry.options
        meter = p["zone"] == "meter"
        same = all(p.get(k) == old.get(k) for k in ("zone", "start", "opening", "unit"))
        spec = {}
        if meter:
            hint = {"suggested_value": old["zone_meter"]} if old.get("zone_meter") else {}
            spec[vol.Required("zone_meter", description=hint)] = EntitySelector(
                EntitySelectorConfig(filter={"domain": "sensor", "device_class": "energy"}))
        seed = "zone_opening" if meter else "zone_prior"
        if same and not meter:
            spec[vol.Optional(seed)] = str
        else:
            hint = {"suggested_value": old["zone_seed"]} if same else {}
            spec[vol.Required(seed, description=hint)] = str
        if p["level"] != "supply":
            for k in LOW_GRID:
                spec[vol.Required(k, description={"suggested_value": old.get(k, "")})] = str
            spec[vol.Required("band_round", default=old.get("band_round", "whole"))] = vol.In(["whole", "fractional"])
        errors = {}
        if values is not None:
            try:
                main = self.hass.states.get(entry.data["meter"])
                if not main or main.attributes.get("unit_of_measurement") != p["unit"]:
                    raise ValueError
                used = (number(main.state) - number(p["opening"])) / (1000 if p["unit"] == "Wh" else 1)
                if used < 0:
                    raise ValueError
                out = {k: v for k, v in p.items() if k not in (*STATEMENT, *LOW_GRID)}
                if p["level"] != "supply":
                    for k in LOW_GRID:
                        number(values[k])
                        out[k] = values[k]
                    out["band_round"] = values["band_round"]
                keep = same and not meter and not values.get(seed)
                if keep and entry.runtime_data["data"].get("dual", {}).get("gap"):
                    raise ValueError
                if keep:
                    for k in ("zone_epoch", "zone_total", "zone_seed"):
                        out[k] = old[k]
                else:
                    prior = number(values[seed])
                    if meter:
                        key = values["zone_meter"]
                        sensor = self.hass.states.get(key)
                        if (not sensor or key == entry.data["meter"] or key in tree(entry.data["meter"], p["submeters"])
                                or sensor.attributes.get("device_class") != "energy"
                                or sensor.attributes.get("state_class") not in ("total_increasing", "total")
                                or sensor.attributes.get("unit_of_measurement") not in ("Wh", "kWh")):
                            raise ValueError
                        unit = sensor.attributes["unit_of_measurement"]
                        if not 0 <= number(sensor.state) / (1000 if unit == "Wh" else 1) - prior <= used:
                            raise ValueError
                        out.update(zone_meter=key, zone_unit=unit)
                    elif prior > used:
                        raise ValueError
                    out.update(zone_seed=format(prior, "f"), zone_total=str(used),
                               zone_epoch=dt_util.utcnow().timestamp())
                return self._save(out)
            except ValueError:
                errors["base"] = "invalid_dual"
        return self.async_show_form(step_id="dual", data_schema=vol.Schema(spec), errors=errors)

    async def async_step_segment(self, user_input=None):
        return self._segment(user_input)

    def _segment(self, values):
        d = self.data
        days = (date.fromisoformat(d["end"]) - date.fromisoformat(d["start"])).days + 1
        total = (number(d["closing"]) - number(d["opening"])) / (1000 if d["unit"] == "Wh" else 1)
        low = number(d.get("low_kwh") or 0)
        left = [days, total - low, low]
        for row in self.parts:
            for index, value in enumerate([row[0], row[1], row[3]]):
                left[index] -= value
        errors = {}
        if values is not None:
            if values.get("restart"):
                self.parts.clear()
                return self._segment(None)
            try:
                row = [number(values.get(key, "0")) for key in ("days", "normal", "rate", "low", "reduced_rate")]
                if not row[0] or row[0] != int(row[0]) or any(a > b for a, b in zip([row[0], row[1], row[3]], left)):
                    raise ValueError
                if row[0] == left[0] and [row[0], row[1], row[3]] != left:
                    raise ValueError
            except ValueError:
                errors["base"] = "invalid_segment"
            else:
                self.parts.append(row)
                if row[0] < left[0]:
                    return self._segment(None)
                d["segments"] = "\n".join(";".join(map(str, part)) for part in self.parts)
                return self._statement(None)
        fields = ["days", "normal", "rate"]
        if low:
            fields += ["low", "reduced_rate"]
        defaults = dict(days=left[0], normal=left[1], low=left[2], rate=d["rate"], reduced_rate=d["reduced_rate"])
        schema = {vol.Required(k, default=str((values or {}).get(k, defaults[k]))): str for k in fields}
        if self.parts:
            schema[vol.Optional("restart", default=False)] = bool
        return self.async_show_form(step_id="segment", errors=errors, data_schema=vol.Schema(schema),
            description_placeholders={"days": str(left[0]), "normal": str(left[1]), "low": str(left[2])})

    async def async_step_statement(self, user_input=None):
        return self._statement(user_input)

    def _statement(self, values):
        d = self.data
        fields = []
        choices = {"grid_round": ["lines", "combined"], "kind": ["settlement", "estimated", "final"],
                   "band_round": ["fractional", "whole"], "vat_round": ["truncate", "nearest"]}
        if d["level"] != "supply":
            fields.extend(("band_round", "grid_round"))
            if number(d.get("low_kwh") or 0):
                fields.extend(LOW_GRID)
        if d["level"] == "full":
            fields.extend(("vat_round", "misc"))
        if d.get("reconcile"):
            fields.extend(k for k in STATEMENT if k not in ("band_round", "grid_round", "vat_round", "misc"))
        if "advance_net" in fields:
            fields.remove("advance_net")
            if d["level"] == "full" and d.get("scheme") == "net_metering":
                fields.insert(fields.index("advance")+1, "advance_net")
        if "segments" in fields and (self.guided or d["advanced"] == "advanced" or d["mode"] != "flat" or number(d["discount"])):
            fields.remove("segments")
        errors = {}
        if values is not None:
            p = {k: v for k, v in d.items() if k not in (*STATEMENT, *LOW_GRID)}
            p.update({k: values.get(k, "") for k in fields})
            if self.guided:
                p["segments"] = d["segments"]
            try:
                usage = number(p["closing"]) - number(p["opening"])
                if p["unit"] == "Wh":
                    usage /= 1000
                result = settle(p, usage, date.fromisoformat(p["end"]), None, {}, None)
            except ChangeError:
                errors["changes"] = "invalid_changes"
            except ValueError:
                errors["base"] = "invalid_statement"
            else:
                if not p.get("reconcile"):
                    return self._save(p)
                self.pending = p
                self.preview = {key: str(result[key]) for key in ("energy_cost", "total", "payable")}
                self.preview["delta"] = str(result.get("payable_difference", "—"))
                return self._review()
            d = {**d, **values}
        schema = {}
        for key in fields:
            if key in choices:
                schema[vol.Required(key, default=d.get(key, choices[key][0]))] = vol.In(choices[key])
            elif key == "advance_net":
                schema[vol.Optional(key, default=bool(d.get(key)))] = bool
            elif key in LOW_GRID:
                schema[vol.Required(key, description={"suggested_value": d.get(key, "")})] = str
            else:
                field = vol.Optional(key, description={"suggested_value": d.get(key, "")})
                schema[field] = TextSelector(TextSelectorConfig(multiline=True)) if key in ("segments", "changes") else str
        return self.async_show_form(step_id="statement", errors=errors, data_schema=vol.Schema(schema))

    def _review(self):
        return self.async_show_form(step_id="review", description_placeholders=self.preview,
            data_schema=vol.Schema({vol.Required("action", default="save"): vol.In(
                ["save", "edit", "rebuild"] if self.guided else ["save", "edit"])}))

    async def async_step_review(self, user_input=None):
        if user_input is None:
            return self._review()
        if user_input["action"] == "rebuild":
            self.data = self.pending
            self.parts = []
            return self._segment(None)
        if user_input["action"] == "edit":
            self.data = self.pending
            return self._statement(None)
        return self._save(self.pending)

    def _save(self, candidate):
        if (self.previous and self.previous != self._snapshot(candidate)
                and self.previous not in self.history):
            self.history.append(self.previous)
        candidate["tariff_history"] = self.history
        return self.async_create_entry(title="", data=candidate)
