"""Optional storage telemetry. Never adjust measured grid flows or tariff credit."""
from decimal import Decimal as D

if __package__:
    from .billing import number, signed
else:
    from billing import number, signed


def read(state, power=False):
    if not state:
        raise ValueError("Missing battery sensor")
    a = state.attributes
    unit = a.get("unit_of_measurement")
    if power and a.get("device_class") == "power" and unit in ("W", "kW"):
        return signed(state.state) * (1000 if unit == "kW" else 1)
    if (not power and a.get("device_class") == "energy" and unit in ("Wh", "kWh")
            and a.get("state_class") in ("total", "total_increasing")):
        return number(state.state) / (1000 if unit == "Wh" else 1)
    raise ValueError("Incompatible battery sensor")


def track(config, runtime, now, period, get, values, info):
    """Keep battery baselines independent of the import/credit ledger."""
    if not config:
        runtime["data"].pop("storage", None)
        return
    dc = config["point"] == "dc"
    info["battery_point"] = config["point"]
    if dc:
        values.pop("site_consumption", None)
        values.pop("self_consumption", None)
    data = runtime["data"]
    log = data.get("storage", {})
    power = "power" in config
    stamp = now.timestamp()
    if log.get("config") != config:
        log = data["storage"] = dict(config=dict(config), period=period,
                                     base=[config["charge_start"], config["discharge_start"]])
        runtime.pop("storage_sample", None)
    if log["period"] != period:
        # Last synchronized reading before the billing boundary.
        log.update(period=period, base=["0", "0"] if power else log.get("last"),
                   gap=False if power else not log.get("last"))
    try:
        if power:
            previous = runtime.pop("storage_sample", None)
            watts = read(get(config["power"]), True)
            if config["direction"] == "discharge":
                watts = -watts
            totals = list(map(D, log["base"]))
            if previous:
                elapsed = stamp - previous[0]
                if 0 <= elapsed <= 120:
                    totals[int(previous[1] < 0)] += abs(previous[1])*D(str(elapsed))/3600000
                else:
                    log["gap"] = True
            elif "time" in log:
                log["gap"] = True
            runtime["storage_sample"] = stamp, watts
            log.update(time=stamp, base=list(map(str, totals)))
        else:
            current = [read(get(config[k])) for k in ("charge", "discharge")]
            if log.get("last") and any(a < D(b) for a,b in zip(current, log["last"])):
                log["gap"] = True
            log["last"] = list(map(str, current))
            if not log["base"]:
                raise ValueError
            totals = [a-D(b) for a,b in zip(current, log["base"])]
        if log.get("gap") or min(totals) < 0:
            raise ValueError
    except ValueError:
        if power:
            log["gap"] = True
        else:
            log.pop("last", None)
        info["battery_status"] = "check_battery"
        return
    charge, discharge = [v.quantize(D("0.000000001")) for v in totals]
    values.update(battery_charge=charge, battery_discharge=discharge)
    info["battery_status"] = "estimated" if power or dc else "measured"
    if dc:
        own = values["production"] - values["grid_export"] - charge + discharge
        if own >= 0:
            values["self_consumption"] = own
        if values["grid_import"] + own >= 0:
            values["site_consumption"] = values["grid_import"] + own
        else:
            info["battery_status"] = "check_battery"
