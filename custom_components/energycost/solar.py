"""Manual settlement rules for a single Greek supply with optional storage."""
from datetime import date, datetime
from decimal import Decimal as D
from functools import lru_cache
import re


def decimal(value):
    text = str(value).strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,10})?", text):
        raise ValueError("Invalid nonnegative value")
    return D(text)


def minute(text):
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):(?:00|15|30|45)", text):
        raise ValueError("Use quarter-hour boundaries")
    return int(text[:2])*60 + int(text[3:])


@lru_cache(maxsize=32)
def windows(spec):
    """Date-specific intervals override recurring ones. End is exclusive."""
    if len(spec) > 16384:
        raise ValueError("Window list too long")
    rules = []
    for line in spec.splitlines():
        if not line.strip():
            continue
        day, start, end, rate, prior = [x.strip() for x in line.split(";")]
        if day != "*":
            day = date.fromisoformat(day).isoformat()
        a, b = minute(start), 1440 if end == "24:00" else minute(end)
        if b <= a or any(day == d and a < y and b > x for d, x, y, *_ in rules):
            raise ValueError("Invalid or overlapping windows")
        rules.append((day, a, b, decimal(rate), decimal(prior)))
    return tuple(rules)


def slot(rules, now):
    local = now.hour*60 + now.minute
    result = -1
    for i, (day, a, b, _, _) in enumerate(rules):
        if a <= local < b:
            if day == now.date().isoformat():
                return i
            if day == "*":
                result = i
    return result


def distribute(rules, start, end, delta):
    """Split short readings at quarter-hour boundaries on the UTC timeline."""
    seconds = int(end.timestamp()) - int(start.timestamp())
    if delta < 0 or seconds < 0 or (seconds > 900 and delta):
        raise ValueError("Missing interval or reset")
    if not seconds:
        return {slot(rules, end): delta}
    if not delta:
        return {}
    cursor, stop = int(start.timestamp()), int(end.timestamp())
    result = {}
    left = delta
    while cursor < stop:
        boundary = min(stop, (cursor//900 + 1)*900)
        index = slot(rules, datetime.fromtimestamp(cursor, end.tzinfo))
        amount = left if boundary == stop else delta*(boundary-cursor)/seconds
        result[index] = result.get(index, D(0)) + amount
        left -= amount
        cursor = boundary
    return result


def timed_cost(p, usage, now, store):
    rules = windows(p["windows"])
    base = decimal(p["rate"])
    seed = decimal(p["seed_kwh"])
    quantities = [rule[4] for rule in rules]
    if sum(quantities) > seed:
        raise ValueError("Window readings exceed initial consumption")
    if not p.get("end"):
        signature = [p["start"], p["opening"], p["windows"], p["seed_kwh"]]
        if store.get("signature") != signature:
            if usage != seed:
                raise ValueError("Update seed and window kWh to current period readings")
            store.clear()
            store.update(signature=signature, time=now.timestamp(), total=str(seed),
                         amounts=[str(x) for x in quantities])
        if store.get("gap") and seed == usage:
            store.update(gap=False, time=now.timestamp(), total=str(seed),
                         amounts=[str(x) for x in quantities])
        if store.get("gap"):
            raise ValueError("Missing interval: re-enter measured totals")
        quantities = list(map(D, store["amounts"]))
        try:
            previous = datetime.fromtimestamp(store["time"], now.tzinfo)
            changes = distribute(rules, previous, now, usage-D(store["total"]))
        except ValueError:
            store["gap"] = True
            raise
        for i, delta in changes.items():
            if i >= 0:
                quantities[i] += delta
        store.update(time=now.timestamp(), total=str(usage), amounts=[str(x) for x in quantities])
    elif usage != seed:
        raise ValueError("Closed interval totals disagree")
    regular = usage-sum(quantities)
    if regular < 0:
        raise ValueError("Invalid window readings")
    amount = regular*base
    free = regular if not base else D(0)
    for rule, quantity in zip(rules, quantities):
        amount += rule[3]*quantity
        if not rule[3]:
            free += quantity
    return amount, free


def balance(imported, exported, production, scheme, credit, price, *, dc=False):
    if min(imported, exported, production, credit, price) < 0 or (not dc and exported > production):
        raise ValueError("Inconsistent PV readings")
    own = production - exported
    result = {"grid_import": imported, "grid_export": exported, "production": production,
              "self_consumption": own, "site_consumption": imported+own,
              "billable_energy": imported}
    if dc:
        # Raw DC generation does not establish site use without the battery deltas.
        result.pop("site_consumption")
        result.pop("self_consumption")
    if scheme == "net_metering":
        net = imported-exported-credit
        result.update(billable_energy=max(net, D(0)), credit_kwh=max(-net, D(0)),
                      credit_used=min(credit, max(imported-exported, D(0))),
                      period_surplus=max(exported-imported, D(0)))
    elif scheme == "net_billing":
        result["export_value"] = exported*price
    return result
