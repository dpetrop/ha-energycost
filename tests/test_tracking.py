"""Synthetic tests with no real meter IDs or household data."""
from datetime import date, datetime, timedelta
from decimal import Decimal as D
from unittest import TestCase

from tracking import allocate, observe, periods, project, tree


class MeterTests(TestCase):
    def test_nested_exclusive_shares(self):
        nodes = tree("root", "sensor.a;main;10\nsensor.b;sensor.a;0")
        shares = allocate(nodes, {"root": 600, "sensor.a": 360, "sensor.b": 120})
        self.assertEqual(list(shares.values()), [240, 240, 120])
        self.assertEqual(sum(shares.values()), 600)

    def test_bad_trees(self):
        for text in ["sensor.a;main;0\nsensor.a;main;0", "sensor.a;sensor.b;0",
                     "sensor.a;sensor.b;0\nsensor.b;sensor.a;0", "sensor.root;main;0",
                     "sensor.a;main;-5"]:
            with self.assertRaises(ValueError):
                tree("sensor.root", text)

    def test_child_exceeds_root(self):
        with self.assertRaises(ValueError):
            allocate(tree("root", "sensor.a;main;0"), {"root": 1, "sensor.a": 2})

    def test_boundary_after_restart(self):
        log = {}
        observe(log, datetime(2026, 12, 31, 23, 58), D(100))
        observe(log, datetime(2027, 1, 1), D(101))
        self.assertEqual(log["starts"], {"2027-01-01": "100"})

    def test_offline_across_midnight(self):
        log = {}
        observe(log, datetime(2026, 12, 31, 21), D(100))
        observe(log, datetime(2027, 1, 1), D(101))
        self.assertEqual(log["starts"], {})

    def test_reset_above_initial(self):
        log = {"last": "500", "starts": {"2026-12-01": "10"}}
        observe(log, datetime(2026, 12, 31), D(200))
        observe(log, datetime(2027, 1, 1, 12), D(510))
        self.assertEqual(log["reset"], "2026-12-31")
        self.assertEqual(log["starts"], {})

    def test_week_and_leap_year(self):
        self.assertEqual(periods(date(2024, 3, 1))["week"], date(2024, 2, 26))

    def test_first_day(self):
        now = datetime(2026, 1, 1, 23, 59)
        self.assertIsNone(project(now, now.date(), date(2026, 1, 31), D(10), {}, "average"))

    def test_projection(self):
        now = datetime(2026, 1, 11)
        self.assertEqual(project(now, date(2026, 1, 1), date(2026, 1, 31),
                                 D(100), {}, "average"), D(310))

    def test_seven_complete_days(self):
        now = datetime(2026, 1, 8)
        start = date(2026, 1, 1)
        history = {(start + timedelta(days=i)).isoformat(): str(i*(i+1)//2)
                   for i in range(8)}
        args = (now, start, date(2026, 1, 9), D(28), history)
        self.assertEqual(project(*args, "rolling"), 36)
        self.assertEqual(project(*args, "weighted"), 38)
        del history["2026-01-03"]
        self.assertIsNone(project(*args, "rolling"))
