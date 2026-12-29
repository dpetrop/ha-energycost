"""Οικιακή διζωνική μέτρηση με ανεξάρτητο καταχωρητή ή τοπικό ωράριο."""
from datetime import datetime
from decimal import Decimal as D
from zoneinfo import ZoneInfo


def reduced_at(instant):
    """Τοπική ώρα Ελλάδας. Τα διαστήματα δεν περιλαμβάνουν τη λήξη."""
    hour = instant.hour
    if 4 <= instant.month <= 10:
        return 2 <= hour < 4 or 11 <= hour < 15
    return 2 <= hour < 5 or 12 <= hour < 15


def split(start, stop, delta):
    """Use UTC elapsed seconds across both DST transitions, bounded work per event."""
    if stop < start or delta < 0:
        raise ValueError("Check clock or meter reset")
    if stop == start:
        return delta if reduced_at(datetime.fromtimestamp(stop, ZoneInfo("Europe/Athens"))) else D(0)
    if stop - start > 86400:
        raise ValueError("Missing daily readings")
    cursor, seconds = start, 0
    while cursor < stop:
        edge = min(stop, (cursor // 3600 + 1) * 3600)
        if reduced_at(datetime.fromtimestamp(cursor, ZoneInfo("Europe/Athens"))):
            seconds += edge - cursor
        cursor = edge
    elapsed = stop - start
    if elapsed > 900 and 0 < seconds < elapsed:
        raise ValueError("Gap across tariff boundary")
    return (delta * seconds / elapsed).quantize(D("0.0000000001"))


def reduced_usage(p, data, now, total, register=None):
    """Keep only one checkpoint. A tariff change must not reassign previous kWh."""
    key = [p["start"], p["opening"], p["unit"], p["zone"], p["zone_epoch"]]
    state = data.setdefault("dual", {})
    if state.get("key") != key:
        state.clear()
        state.update(key=key, low=p["zone_seed"], total=p["zone_total"], time=int(p["zone_epoch"]))
    if state.get("gap"):
        raise ValueError("Reconfigure reduced readings")
    previous = D(state["total"])
    low = D(state["low"])
    if register is not None:
        measured = register - D(p["zone_seed"])
        if measured < D(state.get("last", "0")):
            state["gap"] = True
            raise ValueError("Reduced meter reset")
        if measured > total:
            # Registers can arrive in either order. Wait for the next total.
            raise ValueError("Reduced reading exceeds total")
        state["last"] = str(measured)
        return measured
    if total < previous:
        state["gap"] = True
        raise ValueError("Main reading below checkpoint")
    if total != previous:
        stop = int(now.timestamp())
        try:
            low += split(state["time"], stop, total - previous)
        except ValueError:
            state["gap"] = True
            raise
        state.update(time=stop, low=format(low, "f"), total=str(total))
    if not 0 <= low <= total:
        raise ValueError("Invalid reduced consumption")
    return low


def predict_low(total, low, future):
    if not total or future is None:
        return None
    return min(future, (low * future / total).quantize(D("0.0000000001")))
