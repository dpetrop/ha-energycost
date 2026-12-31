"""Estimate grid flows from whole-site load and AC solar output, without storage."""
from decimal import Decimal as D

if __package__:
    from .billing import number
else:
    from billing import number


def watts(state):
    if not state or state.attributes.get("device_class") != "power":
        raise ValueError("Missing power sensor")
    unit = state.attributes.get("unit_of_measurement")
    if unit not in ("W", "kW"):
        raise ValueError("Expected W or kW")
    return number(state.state) * (1000 if unit == "kW" else 1)


def sample(runtime, instant, load, solar):
    """Hold the last valid pair. Persist energy only, never integrate across downtime."""
    totals = runtime["data"].setdefault("virtual", {})
    previous = runtime.pop("power_sample", None)
    if load is None or solar is None:
        totals["gap"] = True
        return None
    flows = (max(load - solar, 0), max(solar - load, 0), solar)
    runtime["power_sample"] = instant, flows
    if previous:
        elapsed = instant - previous[0]
        if 0 < elapsed <= 120:
            for name, power in zip(("import", "export", "pv"), previous[1]):
                # Store watt-seconds to avoid accumulating rounded kWh.
                totals[name] = str(D(totals.get(name, "0")) + power * D(str(elapsed)))
        elif elapsed:
            totals["gap"] = True
    return flows


def register_kwh(runtime, name):
    energy = runtime["data"]["virtual"].get(name, "0")
    return (D(energy) / 3600000).quantize(D("0.000000001"))
