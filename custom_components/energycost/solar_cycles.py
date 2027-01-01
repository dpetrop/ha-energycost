"""Local, synchronized import/export/production checkpoints. No forecast writes to billing."""
from datetime import date
from decimal import Decimal as D

if __package__:
    from .billing import number
    from .cycles import DAY, KEYS, next_cycle, shift
    from .settlement import settle
else:
    from billing import number
    from cycles import DAY, KEYS, next_cycle, shift
    from settlement import settle


def supported(p):
    return p.get("scheme", "none") != "none" and not p.get("windows") and not p.get("end")


def difference(current, opening):
    amounts = tuple(D(x) - D(y) for x, y in zip(current, opening, strict=True))
    if min(amounts) < 0:
        raise ValueError("Solar register reset. Check all three openings")
    return amounts


def amounts(p, start, end, flows, credit):
    imported, exported, generation = flows
    closed = dict(p, start=start.isoformat(), end=end.isoformat(), credit=str(credit),
                  export_kwh=format(exported, "f"), pv_kwh=format(generation, "f"), reconcile=False)
    return settle(closed, imported, end, None, {}, None)


def closing(p, start):
    edge = next_cycle(p, start)
    if not edge:
        if p.get("cycle_end"):
            return date.fromisoformat(p["cycle_end"])
        return shift(start, 1)-DAY if start.day == 1 else None
    end = edge - DAY
    if p["scheme"] == "net_metering" and p.get("settlement_date"):
        final = date.fromisoformat(p["settlement_date"])
        if start <= final < end:
            return final
    return end


def archive(p, state, history, end, readings):
    start = date.fromisoformat(state["start"])
    flows = difference(readings, state["opening"])
    charges = amounts(p, start, end, flows, state["credit"])
    credit = charges.get("credit_kwh", D(0))
    expired = end.isoformat() == p.get("settlement_date")
    carry = credit if p.get("carry_credit", True) and not expired else D(0)
    row = {k: p[k] for k in KEYS}
    row.update(start=state["start"], end=end.isoformat(), normal=format(flows[0], "f"),
               low="0", status="confirmed")
    history.append(dict(start=state["start"], end=end.isoformat(), rows=[row], level=p["level"],
                        charges={k: str(v) for k, v in charges.items()}, scheme=p["scheme"],
                        opening=state["opening"], closing=readings, credit_in=state["credit"],
                        credit_out=str(carry), settlement=expired, corrections=state.get("corrections", [])))
    state.update(start=(end+DAY).isoformat(), opening=readings, credit=str(carry), corrections=[])


def correct(state, start, credit):
    if start != state["start"]:
        raise ValueError("Period changed")
    value = format(number(credit), "f")
    if D(value) != D(state["credit"]):
        state.setdefault("corrections", []).append([state["credit"], value])
        state["credit"] = value


def project_flows(p, state, now, end, measured, values, info):
    days = state["days"]
    # Partial first days and intervals with missing samples never enter the profile.
    count = len(days)
    method = p.get("forecast", "average")
    info.update(profile_days=min(count, 7) if method != "average" else count, forecast_status="insufficient_history")
    if not end or end < now.date():
        info["forecast_status"] = "missing_period_end"
        return
    if count < (3 if method == "average" else 7):
        return
    recent = days if method == "average" else days[-7:]
    weights = list(range(1, len(recent)+1)) if method == "weighted" else [1]*len(recent)
    remaining = D((end-now.date()).days + 1) - D(now.hour*3600+now.minute*60+now.second)/86400
    predicted = []
    for i, current in enumerate(measured):
        mean = sum(D(row[1][i])*w for row, w in zip(recent, weights))/sum(weights)
        predicted.append(current + (mean*remaining).quantize(D("0.000000001")))
    try:
        result = amounts(p, date.fromisoformat(state["start"]), end, predicted, state["credit"])
    except ValueError:
        info["forecast_status"] = "incomplete_tariff"
        return
    for key in ("grid_import", "grid_export", "production", "billable_energy", "credit_kwh"):
        if key in result:
            values["forecast_" + key] = result[key]
    values["forecast_bill_energy"] = predicted[0]
    values["forecast_bill"] = result.get("net_cost", result["total"])
    if state["start"].endswith("-01") and end == shift(now.date(), 1)-DAY:
        values["forecast_month_cost"] = result["total"]
        values["forecast_month_energy"] = predicted[0]
    info["forecast_status"] = "preliminary" if count < 7 else "estimated"


def update_solar(p, data, now, current, opening, values, info):
    today = now.date()
    auto = p.get("cycle", "manual") != "manual"
    key = [p.get(k) for k in ("start", "opening", "unit", "export_meter", "pv_meter",
                               "export_kwh", "pv_kwh", "scheme", "cycle", "billing_day")]
    state = data.get("solar_cycle", {})
    if state.get("key") != key:
        state = dict(key=key, start=p["start"], opening=[str(opening), p["export_kwh"], p["pv_kwh"]],
                     credit=p.get("credit") or "0", days=[])
        data["solar_cycle"] = state
    if not auto:
        state["credit"] = p.get("credit") or "0"
    start = date.fromisoformat(state["start"])
    end = closing(p, start)
    last = state.get("last")
    readings = [format(v, "f") for v in current]
    if last and any(D(a) < D(b) for a,b in zip(readings, last["values"])):
        state["reset"] = True
    if state.get("reset"):
        raise ValueError("Solar register reset. Check all three openings")
    gap = state.get("gap") or (last and not 0 <= now.timestamp()-last["time"] <= 600)
    midnight = (last and last["date"] == (today-DAY).isoformat() and not gap
                and now.hour == 0 and now.minute < 10)
    if auto and today > end:
        if not midnight or today != end+DAY:
            raise ValueError("Missing midnight solar readings. Set new openings and credit")
        archive(p, state, data.setdefault("bills", []), end, last["values"])
        start = today
        end = closing(p, start)
    if not last or last["date"] != today.isoformat():
        if midnight and state.get("morning") and not state.get("partial"):
            daily = difference(last["values"], state["morning"])
            if daily[1] <= daily[2] or p.get("battery", {}).get("point") == "dc":
                state["days"].append([last["date"], [str(v) for v in daily]])
        state["morning"] = last["values"] if midnight else None
        state["partial"] = not midnight
        state["days"] = [row for row in state["days"] if row[0] >= (today-14*DAY).isoformat()]
        keep = shift(today, -int(p.get("retention", 6))).isoformat()
        history = data.setdefault("bills", [])
        history[:] = [item for item in history if item["end"] >= keep]
    elif gap:
        state["partial"] = True
    state.update(last=dict(date=today.isoformat(), time=now.timestamp(), values=readings), gap=False)
    measured = difference(readings, state["opening"])
    values.update(amounts(p, start, today, measured, state["credit"]))
    values["consumption"] = measured[0]
    info.update(period_start=state["start"], expected_end=end.isoformat() if end else None,
                billing_day=p.get("billing_day") or None,
                next_cycle=(end+DAY).isoformat() if auto else None,
                settlement_date=p.get("settlement_date") or None,
                carry_credit=bool(auto and p["scheme"]=="net_metering" and p.get("carry_credit", True)),
                opening_kwh=state["opening"][0], opening_export=state["opening"][1],
                opening_generation=state["opening"][2], opening_credit=state["credit"],
                price_month=today.isoformat()[:7], estimated=True)
    project_flows(p, state, now, end, measured, values, info)
    if (auto and "forecast_credit_kwh" in values
            and (not info["carry_credit"] or info["settlement_date"] == info["expected_end"])):
        values["forecast_credit_kwh"] = D(0)
    values["forecast_quality"] = info["forecast_status"]
    if auto:
        values["rate_status"] = "confirmed"
    return start, measured[0]
