"""Offline billing. Reference rules from the original dashboard, not official rates."""
import csv
from datetime import date
from decimal import Decimal as D, ROUND_DOWN, ROUND_HALF_UP
import re

PRICES = "rate fixed discount service threshold upper_rate reduced_rate".split()
GRID = "kva transmission network capacity yko1 yko2 yko3 etmear".split()
OTHER = "excise fee_pct vat_pct municipal city tap ert".split()
DATES = "valid_from valid_until free_until discount_until".split()
FIELDS = ["id", "provider", "plan", "mode", *DATES, *PRICES, *GRID, *OTHER]
LEVELS = ("supply", "regulated", "full")


def number(value):
    if isinstance(value, D) and (not value.is_finite() or value.adjusted() > 13 or value.as_tuple().exponent < -10):
        raise ValueError("Invalid decimal precision")
    text = (format(value, "f") if isinstance(value, D) else str(value)).strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,10})?", text):
        raise ValueError("Invalid nonnegative decimal")
    return D(text)


def charge_values(p, level):
    """Only unused charge groups can be incomplete at calculation time."""
    values = dict(p)
    unused = GRID + OTHER if level == "supply" else OTHER if level == "regulated" else []
    for key in unused:
        if not values.get(key):
            values[key] = "0"
    return values


def plan_labels(data):
    """Preserve free-form labels from entries created before separate provider input."""
    provider = data.get("provider", "").strip()
    plan = data.get("plan", "").strip()
    legacy = data.get("contract_name", "").strip()
    if legacy and legacy != f"{provider} {plan}".strip():
        return "", legacy
    return provider, plan


def validate(p, *, draft=False):
    for key in PRICES + GRID + OTHER:
        if not draft or p[key]:
            number(p[key])
    for key in DATES:
        if p.get(key):
            if date.fromisoformat(p[key]).isoformat() != p[key]:
                raise ValueError('Expected YYYY-MM-DD')
    if p.get("valid_from") and p.get("valid_until") and p["valid_from"] > p["valid_until"]:
        raise ValueError("Invalid validity")
    if p["mode"] not in ("flat", "progressive", "threshold"):
        raise ValueError("Unknown tier rule")
    rate_keys = ["rate"]
    if p["mode"] != "flat":
        if p["threshold"] and not number(p["threshold"]):
            raise ValueError("Missing threshold")
        rate_keys.append("upper_rate")
    if p["discount"] and any(p[k] and number(p["discount"]) > number(p[k]) for k in rate_keys):
        raise ValueError("Invalid discount")
    if any(p[k] and number(p[k]) > 100 for k in ("fee_pct", "vat_pct")):
        raise ValueError("Invalid percentage")


def profiles(path):
    if not path.exists():
        return {}
    result = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=";")
        if reader.fieldnames != FIELDS:
            raise ValueError("Invalid CSV header")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("Invalid CSV column count")
            p = {k: v.strip() for k, v in row.items()}
            key = p["id"]
            if not re.fullmatch("[a-z0-9_-]+", key) or key in result or key == "manual":
                raise ValueError("Invalid profile ID")
            validate(p, draft=True)
            result[key] = p
    return result


def money(value):
    return value.quantize(D(".01"), rounding=ROUND_HALF_UP)


MOVEMENTS = ("deposit", "refund", "advance", "balance", "adjustment")
STATEMENT = (*MOVEMENTS, "misc", "actual_payable", "segments", "kind", "vat_round", "band_round",
             "changes", "grid_round", "advance_net")
LOW_GRID = ("low_yko1", "low_yko2", "low_yko3")


def signed(value):
    raw = str(value).strip()
    return -number(raw[1:]) if raw.startswith("-") else number(raw)


def statement(p, values):
    """Keep account movements separate from the cost of the selected period."""
    values["energy_cost"] = values["energy"] + values["reduced"] + values["discount"]
    if not p.get("end") or not p.get("reconcile"):
        return
    for key in MOVEMENTS:
        parse = signed if key in ("balance", "adjustment") else number
        values[key] = money(parse(p.get(key) or 0))
    values["payable"] = (values["total"] + values["deposit"] - values["refund"]
                         - values["advance"] + values["balance"] + values["adjustment"])
    if p.get("advance_net"):
        if p.get("level") != "full" or not values["advance"]:
            raise ValueError("A net advance requires a full statement and a positive amount")
        # Recompute tax on the remaining taxable base, preserving period cost.
        base = values["supply"] + values["regulated"] + values["excise"] - values["advance"]
        rounding = ROUND_HALF_UP if p.get("vat_round") == "nearest" else ROUND_DOWN
        due_vat = (base * number(p["vat_pct"]) / 100).quantize(D(".01"), rounding=rounding)
        values["advance_vat"] = values["vat"] - due_vat
        values["payable"] -= values["advance_vat"]
    if p.get("actual_payable"):
        values["payable_difference"] = values["payable"] - signed(p["actual_payable"])


def segment_cost(rows, days, normal, low):
    totals = [D(0)] * 5
    for row in rows.strip().splitlines():
        count, k, price, reduced, rate = map(number, row.split(";"))
        if not count or count != int(count):
            raise ValueError("Invalid days")
        for i, value in enumerate((count, k, reduced, k * price, reduced * rate)):
            totals[i] += value
    if totals[:3] != [days, normal, low]:
        raise ValueError("Inconsistent subperiods")
    return money(totals[3]), money(totals[4])


def bands(k, days, rounded):
    first, limit = (D(i)*days/120 for i in (1600, 2000))
    if rounded:
        first, limit = (x.to_integral_value(rounding=ROUND_HALF_UP) for x in (first, limit))
    return min(k, first), min(k, limit)-min(k, first), max(D(0), k-limit)


class ChangeError(ValueError):
    """Invalid effective date, field or value."""


def rate_days(p, rates, start, end):
    """Day-weight changes, keeping full precision until the charge is calculated."""
    days = (end - start).days + 1
    weighted = {key: value * days for key, value in rates.items()}
    if not p.get("changes"):
        return weighted
    if not p.get("end"):
        raise ChangeError
    allowed = {"fixed"}
    if p["mode"] == "flat" and not p.get("segments") and not p.get("windows") and p.get("scheme", "none") == "none":
        allowed.update(("rate", "reduced_rate"))
    if p["level"] != "supply":
        allowed.update(("network", "capacity", "transmission", "etmear"))
    if p["level"] == "full":
        allowed.update(("excise", "municipal", "city", "tap", "ert"))
    current = rates.copy()
    last = start
    try:
        for index, row in enumerate(p["changes"].strip().splitlines()):
            stamp, *items = row.split(";")
            day = date.fromisoformat(stamp.strip())
            if (not items or day.isoformat() != stamp.strip() or day < last
                    or (index and day == last) or day > end):
                raise ValueError
            seen = set()
            for item in items:
                key, raw = item.split("=")
                key = key.strip()
                if key not in allowed or key in seen:
                    raise ValueError
                seen.add(key)
                value = number(raw)
                if key == "rate" and value < rates["discount"]:
                    raise ValueError
                weighted[key] += (value - current[key]) * ((end - day).days + 1)
                current[key] = value
            last = day
    except ValueError as exc:
        raise ChangeError from exc
    return weighted


def excess(mode, basis, limit, days, normal):
    if mode == "flat":
        return D(0)
    factor, span = (30, days) if basis == "days30" else (1, 1)
    if normal * factor <= limit * span:
        return D(0)
    return normal if mode == "threshold" else normal - limit * span / factor


def split_supply(p, rows, days, normal, low):
    """Apply each month's prices before rounding. Grid bands span the bill."""
    if (sum(r["normal"] for r in rows) != normal or sum(r["low"] for r in rows) != low
            or sum(r["days"] for r in rows) != days):
        raise ValueError("Incomplete price coverage")
    basis = p.get("basis", "period")
    energy = reduced = fixed = used = D(0)
    for r in rows:
        k = r["normal"]
        limit = number(r["threshold"])
        if basis == "calendar":
            above = excess(p["mode"], basis, limit, r["days"], k)
        elif p["mode"] == "threshold":
            above = k if excess("threshold", basis, limit, days, normal) else D(0)
        else:
            above = min(k, excess(p["mode"], basis, limit, days, used+k))
        used += k
        energy += (k-above)*number(r["rate"]) + above*number(r["upper_rate"])
        reduced += r["low"]*number(r["reduced_rate"])
        fixed += r["days"]*number(r["fixed"])
    return dict(energy=money(energy), reduced=money(reduced), fixed=money(fixed/30))


def bill(p, start, end, total, reduced=0, *, supplied=None, yko=None, timed=None, parts=None):
    """Inclusive dates. Total includes the reduced-zone subset."""
    p = charge_values(p, p["level"])
    validate(p)
    k, low = number(total), number(reduced)
    level = p["level"]
    if level not in LEVELS or end < start or low > k:
        raise ValueError("Invalid period or consumption")
    if ((p.get("valid_from") and start < date.fromisoformat(p["valid_from"]))
            or (p.get("valid_until") and end > date.fromisoformat(p["valid_until"]))):
        raise ValueError("Outside contract")
    n = D((end - start).days + 1)
    v = {key: number(p[key]) for key in PRICES + GRID + OTHER}
    weighted = rate_days(p, v, start, end)
    normal = k - low if supplied is None else supplied
    basis = p.get("basis", "period")
    if (basis == "calendar" and p["mode"] != "flat" and not parts
            and start.replace(day=1) != end.replace(day=1)):
        raise ValueError("Calendar tiers need monthly readings")
    above = excess(p["mode"], basis, v["threshold"], n, normal)
    eligible = normal
    if p.get("discount_until") and v["discount"]:
        cutoff = date.fromisoformat(p["discount_until"])
        if start <= cutoff < end:
            if not p.get("discount_kwh"):
                raise ValueError("Missing eligible normal kWh")
            eligible = number(p["discount_kwh"])
            if eligible > normal:
                raise ValueError("Excess eligible kWh")
        elif cutoff < start:
            eligible = D(0)
    free = 0
    if p.get("free_until"):
        free = max(0, (min(end, date.fromisoformat(p["free_until"])) - start).days + 1)
    out = {
        "fixed": money(weighted["fixed"] / 30),
        "energy": money(timed if timed is not None else (normal - above) * weighted["rate"] / n + above * v["upper_rate"]),
        "reduced": money(low * weighted["reduced_rate"] / n),
        "discount": -money(eligible * v["discount"]),
        "service": money(v["service"] * n / 30),
        "free_service": -money(v["service"] * free / 30),
    }
    if parts:
        out.update(split_supply(p, parts, n, normal, low))
    if p.get("segments"):
        if (not p.get("end") or supplied is not None or timed is not None
                or p["mode"] != "flat" or v["discount"]):
            raise ValueError("Incompatible subperiods")
        out["energy"], out["reduced"] = segment_cost(p["segments"], n, normal, low)
    out["supply"] = sum(out.values())
    out["total"] = out["supply"]
    if level == "supply":
        return out
    if low and (yko is not None or not all(p.get(key) not in (None, "") for key in LOW_GRID)):
        raise ValueError("Reduced-zone rates required")
    rounded = p.get("band_round") == "whole"
    first, second, third = bands(k-low if yko is None else yko, n, rounded)
    transmission = k*weighted["transmission"]/n
    network = k*weighted["network"]/n
    capacity = v["kva"]*weighted["capacity"]/365
    grid = {
        "transmission": money(transmission),
        "network": money(network),
        "capacity": money(capacity),
        "yko1": money(first*v["yko1"]),
        "yko2": money(second*v["yko2"]),
        "yko3": money(third*v["yko3"]),
        "etmear": money(k*weighted["etmear"]/n),
    }
    if low or p.get("zone"):
        for key, quantity in zip(LOW_GRID, bands(low, n, rounded)):
            grid[key] = money(quantity * number(p[key]))
    if p.get("grid_round") == "combined":
        raw = transmission + network + capacity
        grid["grid_rounding"] = money(raw) - sum(grid[key] for key in ("transmission", "network", "capacity"))
    out.update(grid)
    out["regulated"] = sum(grid.values())
    out["total"] += out["regulated"]
    if level == "regulated":
        return out
    extra = {key: money(weighted[key]/365) for key in ("municipal", "city", "tap", "ert")}
    extra["excise"] = money(k*weighted["excise"]/n)
    taxable = out["total"] + extra["excise"]
    extra["fee"] = money((taxable-grid["etmear"])*v["fee_pct"]/100)
    extra["vat"] = (taxable*v["vat_pct"]/100).quantize(D(".01"), rounding=ROUND_HALF_UP if p.get("vat_round") == "nearest" else ROUND_DOWN)
    if p.get("misc"):
        extra["misc"] = money(signed(p["misc"]))
    out.update(extra)
    out["other"] = sum(extra.values())
    out["total"] += out["other"]
    return out
