"""Meter trees, daily boundaries and projections. All internal energy is kWh."""
from datetime import timedelta
from decimal import Decimal as D
import re


def tree(root, spec):
    """Each row is a sensor, its parent (or main), and opening kWh."""
    nodes = {}
    if len(spec) > 32768:
        raise ValueError("Submeter list too long")
    for line in spec.splitlines():
        if not line.strip():
            continue
        key, parent, opening = (v.strip() for v in line.split(";"))
        if not re.fullmatch(r"sensor\.[a-z0-9_]+", key) or key == root or key in nodes:
            raise ValueError("Invalid or duplicate meter")
        if not re.fullmatch(r"[0-9]{1,14}([.,][0-9]{1,10})?", opening):
            raise ValueError("Invalid opening")
        nodes[key] = (root if parent == "main" else parent, D(opening.replace(",", ".")))
    for key in nodes:
        seen = set()
        while key != root:
            if key not in nodes or key in seen:
                raise ValueError("Unknown parent or cycle")
            seen.add(key)
            key = nodes[key][0]
    return nodes


def allocate(nodes, usage):
    remaining = usage.copy()
    for key, (parent, _) in nodes.items():
        remaining[parent] -= usage[key]
    if min(remaining.values()) < 0:
        raise ValueError("Child readings exceed parent or meter reset")
    return remaining


def observe(log, now, value):
    """Persist only boundaries observed while running, never interpolate missing days."""
    day = now.date()
    previous = log.get("last")
    if previous is not None and value < D(previous):
        log["reset"] = day.isoformat()
        log["starts"] = {}
    starts = log.setdefault("starts", {})
    if log.get("day") != day.isoformat():
        if (previous is not None and log.get("day") == (day - timedelta(days=1)).isoformat()
                and now.hour == 0 and now.minute == 0 and not log.get("gap")
                and 0 <= now.timestamp() - log.get("seen", 0) <= 600
                and value >= D(previous)):
            starts[day.isoformat()] = previous
        log["starts"] = {k: v for k, v in starts.items()
                         if k >= (day - timedelta(days=400)).isoformat()}
    log.update(day=day.isoformat(), last=str(value), seen=now.timestamp(), gap=False)


def periods(today):
    return {"today": today, "week": today - timedelta(days=today.weekday()),
            "month": today.replace(day=1), "year": today.replace(month=1, day=1)}


def missing_boundaries(today, starts):
    """Report the exact calendar readings absent from the local checkpoints."""
    required = {key: (day,) for key, day in periods(today).items()}
    month = today.replace(day=1)
    required["yesterday"] = (today - timedelta(days=1), today)
    required["previous_month"] = ((month - timedelta(days=1)).replace(day=1), month)
    missing = {}
    for key, days in required.items():
        absent = [d.isoformat() for d in days if starts.get(d.isoformat()) is None]
        if absent:
            missing["energy_" + key] = absent
    return missing


def project(now, start, end, used, starts, method):
    """Daily average or recent full days. Require at least one elapsed day."""
    today = now.date()
    elapsed = D((today-start).days) + D(now.hour*3600 + now.minute*60 + now.second)/86400
    days = D((end-start).days + 1)
    if elapsed < 1 or days < elapsed:
        return None
    average = used / elapsed
    if method != "average":
        keys = [(today - timedelta(days=i)).isoformat() for i in range(7, -1, -1)]
        if any(k not in starts for k in keys):
            return None
        readings = [D(starts[k]) for k in keys]
        deltas = [b-a for a, b in zip(readings, readings[1:])]
        if min(deltas) < 0:
            return None
        weights = list(range(1, 8)) if method == "weighted" else [1]*7
        average = sum(v*w for v, w in zip(deltas, weights))/sum(weights)
    return (used + average*(days-elapsed)).quantize(D("0.001"))
