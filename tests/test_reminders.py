"""Settlement reminders are local, opt-in and scoped to one supply."""
from datetime import datetime, timedelta
from decimal import Decimal as D
import json
from unittest import TestCase, IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock

from reminders import DEFAULT_DAYS, content, mark_sent, parse_days, reminder, mobile_targets, send_push


class ReminderTests(TestCase):
    def setUp(self):
        self.final = datetime(2027, 1, 7, 9)
        self.settings = dict(scheme="net_metering", cycle="calendar", carry_credit=True,
                             settlement_date="2027-01-07", settlement_alert=True,
                             alert_min="10", alert_days=parse_days(DEFAULT_DAYS))

    def test_schedule(self):
        for day in (30, 7, 1, 0):
            when = self.final - timedelta(days=day)
            self.assertEqual(reminder(self.settings, {}, when, D(10)), ("notify", day))
            self.assertNotEqual(reminder(self.settings, {}, when.replace(hour=8), D(10))[0], "notify")
            self.assertEqual(reminder(self.settings, {}, when.replace(hour=22), D(10))[0], "notify")
        self.assertNotEqual(reminder(self.settings, {}, self.final-timedelta(days=4), D(10))[0], "notify")
        self.assertEqual(reminder(self.settings, {}, self.final+timedelta(days=1), D(10))[0], "dismiss")

    def test_credit_and_context(self):
        for amount in (None, D(0), D("9.9999")):
            self.assertEqual(reminder(self.settings, {}, self.final, amount)[0], "dismiss")
        self.assertEqual(reminder(dict(self.settings, alert_min="0"), {}, self.final, D(0))[0], "dismiss")
        for override in [dict(end="2026-12-30"), dict(cycle="manual"), dict(scheme="pv"),
                         dict(scheme="net_billing"), dict(carry_credit=False),
                         dict(settlement_alert=False), dict(settlement_date="")]:
            p = dict(self.settings, **override)
            self.assertEqual(reminder(p, {}, self.final, D(50))[0], "dismiss")

    def test_persistence(self):
        data = {}
        mark_sent(data, "2027-01-07", 1)
        data = json.loads(json.dumps(data))
        eve = self.final - timedelta(days=1)
        self.assertEqual(reminder(self.settings, data, eve, D(50))[0], "wait")
        self.assertEqual(reminder(self.settings, data, self.final, D(50))[0], "notify")
        self.assertEqual(reminder(self.settings, {}, eve, D(50))[0], "notify")
        changed = dict(self.settings, settlement_date="2027-03-15")
        self.assertEqual(reminder(changed, data, eve, D(50))[0], "dismiss")

    def test_custom_days(self):
        self.assertEqual(parse_days("0, 7, 5,7"), [7, 5, 0])
        for raw in ("", "5,", "366", "-1", "1.5", "a", "1,"*12+"0"):
            with self.assertRaises(ValueError):
                parse_days(raw)

    def test_strings(self):
        for lang, word in (("el", "αύριο"), ("en", "tomorrow")):
            _, message = content("<x>", "2027-01-07", 1, D("10.126"), lang)
            self.assertIn(word, message)
            self.assertNotIn("<x>", message)
            self.assertIn("10,13" if lang == "el" else "10.13", message)
        self.assertIn("<0.01", content("Test", "2027-01-07", 0, D("0.0001"), "en")[1])


class PushTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.services = Mock()
        self.services.async_call = AsyncMock()

    def test_phone_list(self):
        self.assertEqual(mobile_targets(["notify", "mobile_app_", "mobile_app_demo",
                                         "mobile_app_bad.name", "group", "mobile_app_demo"]),
                         ["mobile_app_demo"])

    async def test_only_selected_phone(self):
        await send_push(self.services, "mobile_app_demo", "Title", "Message")
        self.services.async_call.assert_awaited_once_with(
            "notify", "mobile_app_demo", {"title": "Title", "message": "Message"}, blocking=True)

    async def test_missing_and_invalid(self):
        with self.assertLogs("reminders", level="WARNING"):
            await send_push(self.services, "notify", "Title", "Message")
            self.services.has_service.return_value = False
            await send_push(self.services, "mobile_app_demo", "Title", "Message")
        self.services.async_call.assert_not_called()

    async def test_failure_is_private(self):
        self.services.async_call.side_effect = RuntimeError("private details")
        with self.assertLogs("reminders", level="WARNING") as logs:
            await send_push(self.services, "mobile_app_demo", "Title", "Message")
        self.assertNotIn("private details", str(logs.output))
