"""Live estimates and calendar history."""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal as D

from .solar_cycles import supported, update_solar
from .virtual import register_kwh
from .battery import track
from .billing import bill, money, number
from .cycles import KEYS, advance, compute, enabled, forecast_cost
from .settlement import active, settle
from .dual import ATHENS, predict_low, reduced_usage
from .tracking import allocate, missing_boundaries, observe, periods, project


def reading(state):
    if not state or state.attributes.get("unit_of_measurement") not in ("Wh", "kWh"):
        raise ValueError("Missing or incompatible meter")
    value = number(state.state)
    return value / 1000 if state.attributes["unit_of_measurement"] == "Wh" else value


def estimate(p, start, end, used, low=None):
    if p.get("zone") and low is None:
        return None
    if active(p) or used is None or number(p.get("low_kwh", "0")):
        return None
    try:
        return bill(p, start, end, used, low or 0)["total"]
    except ValueError:
        return None


def update(hass, entry, now, nodes, values):
    p, runtime = entry.options, entry.runtime_data
    data = runtime["data"]
    root = entry.data["meter"]
    solar = supported(p)
    if enabled(p) or solar:
        now = now.astimezone(ATHENS)
    today = now.date()
    start = date.fromisoformat(p["start"])
    log = data.setdefault("log", {})
    baseline = [p["start"], p["opening"], p.get("unit", "kWh")]
    if data.get("baseline") != baseline:
        log.pop("reset", None)
        data["baseline"] = baseline
    state = hass.states.get(root)
    try:
        if entry.data.get("solar_power"):
            if not runtime.get("power_sample"):
                raise ValueError("Check whole-house and solar power")
            current = register_kwh(runtime, "import")
        else:
            current = reading(state)
        if not entry.data.get("solar_power") and (state.attributes["unit_of_measurement"] != baseline[2]
                or state.attributes.get("device_class") != "energy"
                or state.attributes.get("state_class") not in ("total", "total_increasing")):
            raise ValueError("Meter unit changed")
    except ValueError:
        log["gap"] = True
        raise
    observe(log, now, current)
    if log.get("reset"):
        raise ValueError("Meter reset: set new start and opening")
    opening = number(p["opening"]) / (1000 if baseline[2] == "Wh" else 1)
    if current < opening:
        log["reset"] = today.isoformat()
        raise ValueError("Reading below opening")
    usage_total = current - opening
    low = None
    pricing = p
    if p.get("zone"):
        register = None
        if p["zone"] == "meter":
            source = hass.states.get(p["zone_meter"])
            register = reading(source)
            if (source.attributes["unit_of_measurement"] != p["zone_unit"]
                    or source.attributes.get("device_class") != "energy"
                    or source.attributes.get("state_class") not in ("total_increasing", "total")):
                raise ValueError("Reduced meter changed")
        low = reduced_usage(p, data, now, usage_total, register)
        values.update(reduced_kwh=low, normal_kwh=usage_total-low)
        pricing = dict(p, low_kwh=format(low, "f"))
    warning = None
    month_low = low
    if solar:
        if entry.data.get("solar_power"):
            export, pv = (register_kwh(runtime, k) for k in ("export", "pv"))
        else:
            export, pv = (reading(hass.states.get(p[k])) for k in ("export_meter", "pv_meter"))
        start, usage_total = update_solar(p, data, now, (current, export, pv), opening,
                                          values, runtime["cycle"])
        track(p.get("battery"), runtime, now, start.isoformat(), hass.states.get,
              values, runtime["cycle"])
        opening = current - usage_total
        runtime["rate"] = number(p["rate"])
    elif enabled(p):
        start, edge, rows, usage_total, reduced = advance(p, data, now, usage_total, low or D(0))
        state_cycle = data["cycle_state"]
        opening = current - usage_total
        latest = rows[-1]
        if low is not None:
            month_low = low-D(state_cycle["month_low"]) if state_cycle.get("month") == today.replace(day=1).isoformat() else None
            low = reduced
            values.update(reduced_kwh=low, normal_kwh=usage_total-low)
        p = dict(p, **{k: latest[k] for k in KEYS})
        if edge:
            p["cycle_end"] = (edge-timedelta(days=1)).isoformat()
        statuses = {r["status"] for r in rows}
        if "missing" in statuses:
            warning = "missing_rates"
        elif statuses != {"confirmed"}:
            warning = "estimated_rates"
        runtime["cycle"] = dict(billing_day=p.get("billing_day") or None,
                                custom_start_day=p.get("cycle_day") if p.get("cycle") == "custom" else None,
                                expected_end=p.get("cycle_end") or None, period_start=start.isoformat(), opening_kwh=str(opening),
                                paid=latest.get("paid"), rate_status=latest["status"], bill_status=warning or "confirmed",
                                price_month=today.isoformat()[:7], price_segments=len(rows),
                                next_cycle=edge.isoformat() if edge else None)
        runtime["rate"] = None if latest["status"] == "missing" else number(latest["rate"])
        values["consumption"] = usage_total
        values["rate_status"] = warning or "confirmed"
        if warning == "missing_rates":
            runtime["quality"] = warning
            return None
        values.update(compute(p, rows))
    else:
        def read_flow(key):
            if entry.data.get("solar_power"):
                return register_kwh(runtime, key.removeprefix("virtual_"))
            return reading(hass.states.get(key))

        values.update(settle(pricing, usage_total, today, now, data, read_flow))
    values["consumption"] = usage_total
    starts = dict(log["starts"])
    starts[start.isoformat()] = str(opening)
    if not solar and enabled(p) and state_cycle.get("month"):
        starts[state_cycle["month"]] = str(current-D(state_cycle["last"]["total"])+D(state_cycle["month_base"]))
    # Recent completed days require readings on both sides of each interval.
    recent = {}
    for offset in range(1, 32):
        day = today - timedelta(days=offset)
        left = starts.get(day.isoformat())
        right = starts.get((day + timedelta(days=1)).isoformat())
        if left is not None and right is not None and D(right) >= D(left):
            recent[day.isoformat()] = float(D(right)-D(left))
    runtime["recent"] = recent
    runtime["missing_boundaries"] = missing_boundaries(today, starts)
    values["history_days"] = len(recent)
    mode = p.get("forecast", "average")
    month_end = today.replace(day=monthrange(today.year, today.month)[1])
    for key, day in periods(today).items():
        if day.isoformat() not in starts:
            continue
        usage = current - D(starts[day.isoformat()])
        if usage < 0:
            continue
        values[f"energy_{key}"] = usage
        if key == "month" and solar:
            if day == start:
                values["month_cost"] = values["total"]
            continue
        if key == "month" and (day >= start or enabled(p)):
            values["month_cost"] = values["total"] if day == start else estimate(p, day, today, usage, month_low if enabled(p) else None)
            future = project(now, day, month_end, usage, starts, mode)
            values["forecast_month_energy"] = future
            values["forecast_month_cost"] = estimate(p, day, month_end, future,
                predict_low(usage, month_low, future) if month_low is not None and (day == start or enabled(p)) else None)
    # Previous month and completed days only when both boundaries exist.
    month = today.replace(day=1)
    previous = (month-timedelta(days=1)).replace(day=1)
    for name, a, b in (("yesterday", today-timedelta(days=1), today),
                       ("previous_month", previous, month)):
        if a.isoformat() in starts and b.isoformat() in starts:
            diff = D(starts[b.isoformat()]) - D(starts[a.isoformat()])
            if diff >= 0:
                values[f"energy_{name}"] = diff
    if active(p) and values.get("month_cost") is not None:
        runtime["quality"] = "forecast_needs_profile"
    elif values.get("energy_month") is None:
        runtime["quality"] = "missing_month_start"
    elif values.get("month_cost") is None:
        runtime["quality"] = "incomplete_tariff"
    elif values.get("forecast_month_energy") is None:
        runtime["quality"] = "insufficient_history"
    elif values.get("forecast_month_cost") is None:
        runtime["quality"] = "incomplete_tariff"
    else:
        runtime["quality"] = "ready"
    if p.get("billing_day") or p.get("cycle") == "custom":
        runtime["quality"] = "ready"
    if solar:
        runtime["quality"] = values["forecast_quality"]
    if warning:
        runtime["quality"] = warning
    budget = number(data.get("budget", 0))
    cost = values.get("month_cost")
    if budget and cost is not None:
        values["budget_remaining"] = budget-cost
        values["budget_usage"] = money(100*cost/budget)
        runtime["budget_exceeded"] = cost > budget
        forecast = values.get("forecast_month_cost")
        if forecast is not None:
            runtime["budget_at_risk"] = forecast > budget
    if not solar and p.get("cycle_end"):
        end = date.fromisoformat(p["cycle_end"])
        if today <= end:
            predicted = project(now, start, end, usage_total, starts, mode)
            if predicted is not None:
                predicted = max(predicted, usage_total)
                values["forecast_bill_energy"] = predicted
                projected_low = predict_low(usage_total, low, predicted) if low is not None else D(0)
                if enabled(p) and usage_total == 0:
                    projected_low = D(0)
                if enabled(p) and projected_low is not None:
                    try:
                        amount, status = forecast_cost(entry.options, rows, now, end,
                            predicted-usage_total, projected_low-(low or 0), state_cycle.get("payment"))
                    except ValueError:
                        amount, status = None, "incomplete_tariff"
                    values["forecast_bill"] = amount
                    runtime["cycle"]["forecast_status"] = status
                elif not enabled(p):
                    values["forecast_bill"] = estimate(p, start, end, predicted, projected_low)
            if (p.get("billing_day") or p.get("cycle") == "custom") and not warning:
                runtime["quality"] = runtime["cycle"].get("forecast_status", "insufficient_history")
                if runtime["quality"] == "confirmed":
                    runtime["quality"] = "ready"
    if not nodes:
        return None
    usage = {root: values.get("site_consumption", current-opening)}
    try:
        child_logs = data.setdefault("children", {})
        issue = None
        for key, (_, initial) in nodes.items():
            try:
                value = reading(hass.states.get(key))
            except ValueError as err:
                issue = str(err)
                continue
            history = child_logs.setdefault(key, {})
            if history.get("baseline") != [p["start"], str(initial)]:
                history.clear()
                history["baseline"] = [p["start"], str(initial)]
            # A submeter follows the billing boundary, not the monthly rate change.
            period = start.isoformat()
            if history.get("period", period) != period:
                last = history.get("last")
                if (last is None or history.get("day") != (start-timedelta(days=1)).isoformat()
                        or today != start or not 0 <= now.timestamp()-history.get("seen",0) <= 600):
                    history["missing"] = True
                else:
                    history.update(opening=last, missing=False)
            history.update(period=period, day=today.isoformat(), seen=now.timestamp())
            if "last" in history and value < D(history["last"]):
                history["reset"] = True
            history["last"] = str(value)
            if history.get("reset"):
                issue = "Submeter reset"
            if history.get("missing"):
                issue = "Check submeter opening"
            usage[key] = value - D(history.get("opening", str(initial)))
        if issue:
            return issue
        parts = allocate(nodes, usage)
    except ValueError as err:
        return str(err)
    total = values["total"]
    scope = p.get("allocation", "variable")
    if scope != "full":
        total = values["energy"] + values["discount"] + values["reduced"]
        if scope == "variable":
            total += values.get("regulated", 0) - values.get("capacity", 0)
    remainder = total
    cumulative = D(0)
    for key, quantity in parts.items():
        name = "unallocated" if key == root else key.split(".", 1)[1]
        values["part_" + name] = quantity
        if usage[root]:
            cumulative += quantity
            after = total - money(total*cumulative/usage[root])
            values["cost_" + name] = remainder - after
            remainder = after
    return None
