"""Local monthly meter checkpoints. Only JSON primitives go into HA Store."""
import csv
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal as D
from io import StringIO

if __package__:
    from .billing import PRICES, GRID, OTHER, DATES, LOW_GRID, bill, number
else:
    from billing import PRICES, GRID, OTHER, DATES, LOW_GRID, bill, number

KEYS = ("rate", "reduced_rate", "fixed", "threshold", "upper_rate")
DAY = timedelta(days=1)


def shift(day, months):
    year, m = divmod(day.year*12 + day.month-1 + months, 12)
    return date(year, m+1, 1)


def closing_day(raw):
    value = (raw or "").strip()
    if not value:
        return ""
    if not (value.isascii() and value.isdigit() and len(value) <= 2 and 1 <= int(value) <= 31):
        raise ValueError("Closing day must be 1–31")
    return str(int(value))


def next_cycle(p, start):
    if p.get("cycle", "manual") == "manual":
        return None
    if p.get("billing_day"):
        month = start.replace(day=1)
        for _ in range(2):
            last = min(int(p["billing_day"]), monthrange(month.year, month.month)[1])
            close = month.replace(day=last)
            if close >= start:
                return close + DAY
            month = shift(month, 1)
    n = int(p["cycle_day"]) if p["cycle"] == "custom" else 1
    month = start.replace(day=1)
    for _ in range(2):
        boundary = month.replace(day=min(n, monthrange(month.year, month.month)[1]))
        if boundary > start:
            return boundary
        month = shift(month, 1)


def enabled(p):
    return not p.get("end") and (p.get("cycle", "manual") != "manual"
           or p.get("monthly") or p.get("basis") == "calendar")


def prices(p, day, payment=None):
    month = day.isoformat()[:7]
    initial = p["start"][:7]
    rates = {initial: {key: p[key] for key in KEYS}}
    rates.update(p.get("schedule", {}))
    if month < initial:
        raise ValueError("Month before start")
    if month in rates or not p.get("monthly"):
        return dict(rates.get(month, rates[initial]), status="confirmed")
    latest = max(k for k in rates if k < month)
    if payment:
        for key in rates.keys() & payment.keys():
            rates[key] = choose_rate(rates[key], payment[key])
    result = {k: rates[latest][k] for k in KEYS}
    result["status"] = "previous"
    fallback = p.get("fallback", "previous")
    if fallback == "average":
        previous = [shift(day, -i).isoformat()[:7] for i in range(1, 4)]
        if all(m in rates for m in previous):
            for key in ("rate", "reduced_rate", "upper_rate", "fixed"):
                result[key] = format((sum(number(rates[m][key]) for m in previous)
                                      / 3).quantize(D("0.0000000001")), "f")
            result["status"] = "average"
        else:
            result["status"] = "missing"
    elif fallback == "unavailable":
        result["status"] = "missing"
    return result


def choose_rate(rate, paid):
    if not rate.get("late"):
        return rate
    return dict(rate, **(rate["ontime"] if paid else rate["late"]), paid=paid)


def segment(p, state, end, total, low):
    a = date.fromisoformat(state["since"])
    delta = total - D(state["base"])
    reduced = low - D(state["low_base"])
    if not 0 <= reduced <= delta or end < a:
        raise ValueError("Check monthly meter readings")
    rate = prices(p, a, state.get("payment"))
    if rate["status"] == "confirmed":
        rate = choose_rate(rate, state.get("payment", {}).get(a.isoformat()[:7], rate.get("paid", True)))
    return dict(rate, start=a.isoformat(), end=end.isoformat(), days=(end-a).days+1,
                normal=format(delta-reduced, "f"), low=format(reduced, "f"))


def compute(p, rows):
    if any(r["status"] == "missing" for r in rows):
        return {}
    parts = [dict(r, normal=D(r["normal"]), low=D(r["low"])) for r in rows]
    low = sum(r["low"] for r in parts)
    total = sum(r["normal"] for r in parts) + low
    result = bill(p, date.fromisoformat(rows[0]["start"]), date.fromisoformat(rows[-1]["end"]),
                  total, low, parts=parts)
    result["energy_cost"] = result["energy"] + result["reduced"] + result["discount"]
    return result


def forecast_cost(p, rows, now, end, extra, low_extra, payment=None):
    """Extend a copy of the measured intervals with projected usage only."""
    today = now.date()
    if end < today or not 0 <= low_extra <= extra:
        raise ValueError("Invalid forecast")
    parts = [dict(row) for row in rows]
    cursor = today
    seconds_today = now.hour * 3600 + now.minute * 60 + now.second
    remaining = ((end - today).days + 1) * 86400 - seconds_today
    normal = extra - low_extra
    while cursor <= end:
        stop = min(end, shift(cursor, 1) - DAY)
        seconds = ((stop - cursor).days + 1) * 86400 - seconds_today
        if cursor == today:
            row = parts[-1]
        else:
            row = dict(prices(p, cursor, payment), start=cursor.isoformat(), normal="0", low="0")
            parts.append(row)
        row["days"] = (stop - date.fromisoformat(row["start"])).days + 1
        row["end"] = stop.isoformat()
        for key, quantity in (("normal", normal), ("low", low_extra)):
            share = quantity if stop == end else (quantity*seconds/remaining).quantize(D("0.0000000001"))
            row[key] = format(D(row[key])+share, "f")
            if key == "normal":
                normal -= share
            else:
                low_extra -= share
        seconds_today = 0
        remaining -= seconds
        cursor = stop + DAY
    status = {row["status"] for row in parts}
    if "missing" in status:
        return None, "missing_rates"
    return compute(p, parts)["total"], "confirmed" if status == {"confirmed"} else "estimated_rates"


def revise(item, month, rate):
    """Explicit revaluation using the original contract and metered quantities."""
    rows = [dict(r, **rate, status="confirmed") if r["start"][:7] == month else r
            for r in item["rows"]]
    result = compute(item["contract"], rows)
    item.setdefault("original", dict(rows=item["rows"], charges=item["charges"]))
    item.update(rows=rows, charges={k: str(v) for k, v in result.items()})


def advance(p, data, now, total, low):
    """Absolute kWh since the configured seed. Close before consuming new deltas."""
    day = now.date()
    key = [p.get(k) for k in ("start", "opening", "unit", "cycle", "zone", "zone_meter",
                               "zone_seed", "zone_epoch" if p.get("zone") == "deddie" else "zone_unit")]
    if p.get("cycle") == "custom":
        key.append(p["cycle_day"])
    if p.get("billing_day"):
        key.append(["closing", p["billing_day"]])
    state = data.get("cycle_state", {})
    if state.get("key") != key:
        state = dict(key=key, since=p["start"], start=p["start"], base="0", low_base="0",
                     opening="0", low_opening="0", rows=[])
        data["cycle_state"] = state
    start = date.fromisoformat(state["start"])
    since = date.fromisoformat(state["since"])
    boundary = next_cycle(p, start)
    edge = min(shift(since, 1), boundary or date.max)
    # A fixed contract needs no price split if the first-of-month sample is missing.
    if (p.get("billing_day") and not p.get("monthly") and p.get("basis") != "calendar"
            and edge < boundary and day >= edge):
        last = state.get("last")
        if (not last or day != edge or state.get("gap") or now.hour or now.minute >= 10
                or last["day"] != (edge-DAY).isoformat()
                or not 0 <= now.timestamp()-last["time"] <= 600):
            edge = boundary
    history = data.setdefault("bills", [])
    keep = shift(day, -int(p.get("retention", 6))).isoformat()
    if day >= edge:
        last = state.get("last")
        if (not last or day != edge or last["day"] != (edge-DAY).isoformat()
                or now.hour or now.minute >= 10 or not 0 <= now.timestamp()-last["time"] <= 600
                or state.get("gap")):
            raise ValueError("Missing midnight reading. Set a new start and opening")
        row = segment(p, state, edge-DAY, D(last["total"]), D(last["low"]))
        rows = [*state["rows"], row]
        if boundary == edge:
            try:
                charges = compute(p, rows)
            except ValueError:
                charges = {}
            fields = (*PRICES, *GRID, *OTHER, *DATES, *LOW_GRID, "basis", "mode", "zone",
                      "band_round", "level", "discount_kwh", "grid_round", "vat_round")
            contract = {k: p[k] for k in fields if k in p}
            history.append(dict(contract=contract, start=state["start"], end=row["end"], rows=rows,
                                level=p["level"], charges={k: str(v) for k, v in charges.items()}))
            state.update(start=edge.isoformat(), opening=last["total"], low_opening=last["low"])
            rows = []
            start = edge
            boundary = next_cycle(p, start)
        state.update(rows=rows, since=edge.isoformat(), base=last["total"], low_base=last["low"])
    history[:] = [item for item in history if item["end"] >= keep]
    if state.get("payment"):
        last_payment = max(state["payment"])
        relevant = min(state["start"][:7], shift(day, -3).isoformat()[:7])
        state["payment"] = {k: v for k, v in state["payment"].items()
                            if k >= relevant or k == last_payment}
    if state["since"].endswith("-01"):
        state.update(month=state["since"], month_low=state["low_base"], month_base=state["base"])
    # Only explicitly confirmed corrections may replace an open bill's past segments.
    for saved in state["rows"]:
        override = p.get("schedule", {}).get(saved["start"][:7])
        if override:
            override = choose_rate(override, state.get("payment", {}).get(saved["start"][:7], override.get("paid", True)))
        if override and any(saved[k] != override[k] for k in KEYS):
            saved.setdefault("original", {k: saved[k] for k in KEYS})
        if override:
            saved.update(override, status="confirmed")
    row = segment(p, state, day, total, low)
    state.update(last=dict(day=day.isoformat(), time=now.timestamp(),
                           total=str(total), low=str(low)), gap=False)
    rows = [*state["rows"], row]
    return start, boundary, rows, total-D(state["opening"]), low-D(state["low_opening"])


def export_csv(history):
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(["bill_start", "bill_end", "scope", "from", "to", "normal_kwh",
                     "reduced_kwh", *KEYS, "status", "bill_eur", "actual_eur", "original_eur", "on_time",
                     "solar_scheme", "export_kwh", "generation_kwh", "credit_in_kwh",
                     "credit_out_kwh", "settlement", "net_cost_eur", "credit_used_kwh", "period_surplus_kwh", "billable_kwh"])
    for item in history:
        for i, row in enumerate(item["rows"]):
            writer.writerow([item["start"], item["end"], item["level"], row["start"], row["end"],
                             row["normal"], row["low"], *(row[k] for k in KEYS), row["status"],
                             "" if i else item["charges"].get("total", ""),
                             "" if i else item.get("actual", ""),
                             "" if i else item.get("original", {}).get("charges", {}).get("total", ""),
                             row.get("paid", ""), item.get("scheme", ""),
                             item["charges"].get("grid_export", ""), item["charges"].get("production", ""),
                             item.get("credit_in", ""), item.get("credit_out", ""), item.get("settlement", ""),
                             item["charges"].get("net_cost", ""), item["charges"].get("credit_used", ""),
                             item["charges"].get("period_surplus", ""), item["charges"].get("billable_energy", "")])
    return stream.getvalue()
