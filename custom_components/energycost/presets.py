"""Versioned local supply presets, independent of user and network charges."""
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from .billing import number
else:
    from billing import number

RATES = ("rate", "reduced_rate", "upper_rate", "fixed", "threshold")
FIELDS = {"id", "revision", "provider", "product", "variant", "customer", "color",
          "month", "source", "mode", "basis", *RATES}


def load_catalog(path=None):
    raw = (path or Path(__file__).with_name("catalog.json")).read_bytes()
    if len(raw) > 1024 * 1024:
        raise ValueError("Catalog too large")
    doc = json.loads(raw)
    if (doc["schema_version"] != 1 or doc["units"] !=
            {"energy": "EUR/kWh", "fixed": "EUR/30 days", "threshold": "kWh"}):
        raise ValueError("Unknown schema or units")
    date.fromisoformat(doc["checked"])
    plans = {}
    for item in doc["plans"]:
        key = item["id"]
        if (set(item) != FIELDS or not re.fullmatch("[a-z0-9-]{1,80}", key) or key in plans
                or type(item["revision"]) is not int or item["revision"] < 1
                or item["customer"] not in ("residential", "business")
                or item["color"] not in ("blue", "green", "yellow")
                or item["basis"] not in ("period", "days30", "calendar")
                or item["mode"] not in ("flat", "threshold", "progressive")
                or not all(isinstance(item[k], str) and item[k].strip() for k in FIELDS-{"revision","month"})
                or urlsplit(item["source"]).scheme != "https" or not urlsplit(item["source"]).hostname):
            raise ValueError("Invalid plan")
        if item["month"] is not None:
            date.fromisoformat(item["month"]+"-01")
        if (item["month"] is None) != (item["color"] == "blue"):
            raise ValueError("Missing pricing month")
        for field in RATES:
            number(item[field])
        if item["mode"] != "flat" and not number(item["threshold"]):
            raise ValueError("Missing tier")
        plans[key] = item
    return plans


def matches(plans, customer, provider, color):
    return {k: v for k, v in plans.items() if v["customer"] == customer and
            provider in ("*", v["provider"]) and color in ("*", v["color"])}


def preset(item, start, end="", dual=False):
    """Only copy supply values. Never carry monthly prices to a different month."""
    month = item["month"]
    stale = month and (start[:7] != month or (end and end[:7] != month))
    result = {k: item[k] for k in (*RATES, "mode", "basis", "provider")}
    if stale:
        for key in ("rate", "fixed", "reduced_rate", "upper_rate"):
            result[key] = "" if key != "upper_rate" or item["mode"] != "flat" else "0"
        if not dual and not end:
            result["reduced_rate"] = "0"
    result.update(plan=item["product"], discount="0", catalog_id=item["id"],
                  catalog_revision=item["revision"], catalog_source=item["source"],
                  catalog_variant=item["variant"], catalog_month=month or "")
    return result
