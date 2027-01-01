"""Settlement for open and closed periods."""
from datetime import date
from decimal import Decimal as D

if __package__:
    from .billing import bill, money, number, statement
    from .solar import balance, timed_cost
else:
    from billing import bill, money, number, statement
    from solar import balance, timed_cost


def active(p):
    return p.get("scheme", "none") != "none" or bool(p.get("windows"))


def settle(p, usage, end, now, data, read):
    scheme = p.get("scheme", "none")
    start = date.fromisoformat(p["start"])
    extra = {}
    if scheme != "none":
        flows = {}
        for name in ("export", "pv"):
            if p.get("end"):
                flows[name] = number(p[name + "_kwh"])
                continue
            key = p[name + "_meter"]
            value = read(key)
            baseline = [key, p["start"], p[name + "_kwh"]]
            log = data.setdefault("solar_" + name, {})
            if log.get("baseline") != baseline:
                log.clear()
                log["baseline"] = baseline
            if value < D(log.get("last", "0")):
                log["reset"] = True
            if log.get("reset"):
                raise ValueError("PV meter reset")
            log["last"] = str(value)
            flows[name] = value - number(baseline[2])
        extra = balance(usage, flows["export"], flows["pv"], scheme,
                        number(p.get("credit") or 0), number(p.get("sell_rate") or 0),
                        dc=p.get("battery", {}).get("point") == "dc")
    amount = None
    if p.get("windows"):
        amount, free = timed_cost(p, usage, now, data.setdefault("windows", {}))
        extra["free_energy"] = free.quantize(D("0.001"))
    yko = extra.get("site_consumption") if scheme == "net_metering" and p.get("yko_basis") == "site" else None
    values = bill(p, start, end, usage, p.get("low_kwh", "0"),
                  supplied=extra.get("billable_energy"), yko=yko, timed=amount)
    if "export_value" in extra:
        extra["export_value"] = money(extra["export_value"])
        extra["net_cost"] = values["total"] - extra["export_value"]
    values.update(extra)
    statement(p, values)
    return values
