"""Synthetic PV and time-of-use examples, no external prices."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from unittest import TestCase
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from solar import balance, distribute, slot, timed_cost, windows


class SolarTests(TestCase):
    def test_net_metering(self):
        v = balance(600, 90, 300, "net_metering", 10, 0)
        self.assertEqual((v["billable_energy"], v["self_consumption"],
                          v["site_consumption"], v["credit_kwh"]), (500, 210, 810, 0))

    def test_surplus(self):
        v = balance(50, 90, 100, "net_metering", 10, 0)
        self.assertEqual((v["billable_energy"], v["credit_kwh"]), (0, 50))

    def test_net_billing(self):
        v = balance(600, 90, 300, "net_billing", 0, D("0.06"))
        self.assertEqual((v["billable_energy"], v["export_value"]), (600, D("5.40")))

    def test_inconsistent(self):
        for v in [(1, 2, 1), (-1, 0, 1), (10, -1, 0)]:
            with self.assertRaises(ValueError):
                balance(*v, "pv", 0, 0)


class TimeTests(TestCase):
    def setUp(self):
        self.p = {"rate": "0.115", "windows": "*;13:00;16:00;0;40",
                  "seed_kwh": "600", "start": "2026-12-01", "opening": "0"}
        self.now = datetime(2026, 12, 1, 12, 55, tzinfo=timezone.utc)

    def test_closed(self):
        self.p["end"] = "2026-12-29"
        self.assertEqual(timed_cost(self.p, D(600), None, {}), (D("64.40"), 40))

    def test_missing_prior(self):
        with self.assertRaises(ValueError):
            timed_cost(self.p, D(610), self.now, {})

    def test_boundaries(self):
        rules = windows("*;13:00;16:00;0;0\n2026-12-01;13:00;13:15;0.05;0")
        for hour, minute, expected in [(13, 0, 1), (13, 15, 0), (16, 0, -1)]:
            self.assertEqual(slot(rules, self.now.replace(hour=hour, minute=minute)), expected)

    def test_overlap(self):
        for line in ["*;10:00;10:00;0;0", "*;10:05;13:00;0;0",
                     "*;10:00;11:00;0;0\n*;10:45;12:00;0;0"]:
            with self.assertRaises(ValueError):
                windows(line)

    def test_live_and_restart(self):
        data = {}
        timed_cost(self.p, D(600), self.now, data)
        end = self.now + timedelta(minutes=10)
        self.assertEqual(timed_cost(self.p, D(602), end, data), (D("64.515"), 41))
        self.assertEqual(timed_cost(self.p, D(602), end, dict(data)), (D("64.515"), 41))

    def test_gap_and_reset(self):
        for reading in (599, 601):
            data = {}
            timed_cost(self.p, D(600), self.now, data)
            with self.assertRaises(ValueError):
                timed_cost(self.p, D(reading), self.now + timedelta(hours=1), data)
            self.assertTrue(data["gap"])

    def test_dst(self):
        try:
            tz = ZoneInfo("Europe/Athens")
        except ZoneInfoNotFoundError:
            self.skipTest("Run in Home Assistant with timezone data")
        for month, day, hour in ((3, 29, 2), (10, 25, 3)):
            start = datetime(2026, month, day, hour, 55, tzinfo=tz)
            end = datetime.fromtimestamp(start.timestamp()+600, tz)
            rules = windows("*;03:00;03:30;0;0")
            result = distribute(rules, start, end, D(2))
            self.assertEqual(sum(result.values()), 2)
            self.assertEqual(result.get(0, 0), 0 if month == 3 else 1)
