"""Live estimates and calendar history."""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal as D

from .billing import bill, money, number
from .settlement import active, settle
from .dual import reduced_usage, predict_low
from .tracking import allocate, observe, periods, project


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
    today = now.date()
    start = date.fromisoformat(p["start"])
    log = data.setdefault("log", {})
    baseline = [p["start"], p["opening"], p.get("unit", "kWh")]
    if data.get("baseline") != baseline:
        log.pop("reset", None)
        data["baseline"] = baseline
    state = hass.states.get(root)
    try:
        current = reading(state)
        if (state.attributes["unit_of_measurement"] != baseline[2]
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
    values.update(settle(pricing, usage_total, today, now, data, lambda key: reading(hass.states.get(key))))
    values["consumption"] = usage_total
    starts = dict(log["starts"])
    starts[start.isoformat()] = str(opening)
    # Recent completed days require readings on both sides of each interval.
    recent = {}
    for offset in range(1, 32):
        day = today - timedelta(days=offset)
        left = starts.get(day.isoformat())
        right = starts.get((day + timedelta(days=1)).isoformat())
        if left is not None and right is not None and D(right) >= D(left):
            recent[day.isoformat()] = float(D(right)-D(left))
    runtime["recent"] = recent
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
        if key == "month" and day >= start:
            values["month_cost"] = values["total"] if day == start else estimate(p, day, today, usage)
            future = project(now, day, month_end, usage, starts, mode)
            values["forecast_month_energy"] = future
            values["forecast_month_cost"] = estimate(p, day, month_end, future,
                predict_low(usage, low, future) if low is not None and day == start else None)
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
    budget = number(data.get("budget", 0))
    cost = values.get("month_cost")
    if budget and cost is not None:
        values["budget_remaining"] = budget-cost
        values["budget_usage"] = money(100*cost/budget)
        runtime["budget_exceeded"] = cost > budget
        forecast = values.get("forecast_month_cost")
        if forecast is not None:
            runtime["budget_at_risk"] = forecast > budget
    if p.get("cycle_end"):
        end = date.fromisoformat(p["cycle_end"])
        if today <= end:
            predicted = project(now, start, end, current-opening, starts, mode)
            values["forecast_bill"] = estimate(p, start, end, predicted,
                predict_low(usage_total, low, predicted) if low is not None else None)
    if not nodes:
        return None
    usage = {root: values.get("site_consumption", current-opening)}
    try:
        child_logs = data.setdefault("children", {})
        for key, (_, initial) in nodes.items():
            value = reading(hass.states.get(key))
            history = child_logs.setdefault(key, {})
            if history.get("baseline") != [p["start"], str(initial)]:
                history.clear()
                history["baseline"] = [p["start"], str(initial)]
            if "last" in history and value < D(history["last"]):
                history["reset"] = True
            history["last"] = str(value)
            if history.get("reset"):
                raise ValueError("Submeter reset")
            usage[key] = value - initial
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
