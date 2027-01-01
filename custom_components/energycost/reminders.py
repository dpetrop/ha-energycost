"""One local reminder per supply, settlement date and configured milestone."""
from datetime import date
from decimal import Decimal
from html import escape
import asyncio
import logging
import re

_LOGGER = logging.getLogger(__name__)

DEFAULT_DAYS = "30, 7, 1, 0"


def parse_days(raw):
    parts = [part.strip() for part in raw.split(",")]
    if len(parts) > 12 or not all(
        part.isascii() and part.isdigit() and len(part) <= 3 and int(part) <= 365
        for part in parts
    ):
        raise ValueError("Invalid settlement milestones")
    return sorted({int(part) for part in parts}, reverse=True)


def eligible(options):
    return (options.get("scheme") == "net_metering" and not options.get("end")
            and options.get("cycle") in ("calendar", "custom")
            and options.get("carry_credit", True))


def reminder(options, data, now, credit):
    """Return dismiss, wait or notify. Caller supplies Athens local time."""
    final = options.get("settlement_date")
    if not eligible(options) or not final or not options.get("settlement_alert"):
        return "dismiss", None
    days = (date.fromisoformat(final) - now.date()).days
    if days < 0 or credit is None or credit <= 0 or credit < Decimal(options.get("alert_min", "0")):
        return "dismiss", None
    sent = data.get("settlement_sent", {})
    if now.hour < 9 or days not in options["alert_days"]:
        return ("dismiss" if sent.get("date") != final else "wait"), None
    if sent.get("date") == final and days in sent["days"]:
        return "wait", None
    return "notify", days


def mark_sent(data, final, days):
    if data.get("settlement_sent", {}).get("date") != final:
        data["settlement_sent"] = {"date": final, "days": []}
    data["settlement_sent"]["days"].append(days)


def content(name, final, days, credit, language):
    supply = escape(" ".join(name.split())).replace("[", "［").replace("]", "］")
    quantity = format(credit, ".2f") if credit >= Decimal("0.01") else "<0.01"
    if "." in quantity:
        quantity = quantity.rstrip("0").rstrip(".")
    stamp = date.fromisoformat(final).strftime("%d/%m/%Y")
    if language == "el":
        when = "σήμερα" if not days else ("αύριο" if days == 1 else f"σε {days} ημέρες")
        return ("EnergyCost · Εκκαθάριση πλεονάσματος",
                f"{supply} — Τελική εκκαθάριση {when} ({stamp}). "
                f"Τρέχον εκτιμώμενο πλεόνασμα {quantity.replace('.', ',')} kWh. "
                "Το υπόλοιπο μπορεί να αλλάξει έως την εκκαθάριση.")
    when = "today" if not days else ("tomorrow" if days == 1 else f"in {days} days")
    return ("EnergyCost · Surplus settlement",
            f"{supply} — Final settlement {when} ({stamp}). "
            f"Current estimated surplus is {quantity} kWh. "
            "The balance may change before settlement.")


def mobile_targets(services):
    """Only allow named Companion App actions, never broadcast or arbitrary actions."""
    return sorted({key for key in services if re.fullmatch(r"mobile_app_[a-z0-9_]+", key)})


async def send_push(services, target, title, message):
    """A failed phone must not interrupt billing or another phone."""
    if not mobile_targets([target]) or not services.has_service("notify", target):
        _LOGGER.warning("EnergyCost mobile notification target unavailable")
        return
    try:
        await asyncio.wait_for(services.async_call(
            "notify", target, {"title": title, "message": message}, blocking=True
        ), timeout=30)
    except Exception:
        # External notification handlers may include personal data in exceptions.
        _LOGGER.warning("EnergyCost mobile notification failed")
