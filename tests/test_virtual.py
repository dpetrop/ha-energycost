"""Virtual grid registers use synthetic values only."""
from decimal import Decimal as D
from types import SimpleNamespace
from unittest import TestCase

from virtual import register_kwh, sample, watts


class VirtualTests(TestCase):
    def setUp(self):
        self.r = {"data": {}}

    def test_units(self):
        def read(value, unit, kind="power"):
            return watts(SimpleNamespace(state=value, attributes={
                "unit_of_measurement": unit, "device_class": kind}))

        self.assertEqual(read("1.45", "kW"), 1450)
        self.assertEqual(read("0", "W"), 0)
        for args in [("-1", "W"), ("1", "Wh"), ("0", "W", "energy"),
                     ("nan", "W"), ("unknown", "W"), ("unavailable", "W")]:
            with self.assertRaises(ValueError):
                read(*args)
        with self.assertRaises(ValueError):
            watts(None)

    def test_flows_and_steady_power(self):
        self.assertEqual(sample(self.r, 0, 3600, 0), (3600, 0, 0))
        self.assertEqual(sample(self.r, 10, 1800, 5400), (0, 3600, 5400))
        self.assertEqual(sample(self.r, 20, 1800, 1800), (0, 0, 1800))
        sample(self.r, 30, 1800, 1800)
        self.assertEqual(register_kwh(self.r, "import"), D(".01"))
        self.assertEqual(register_kwh(self.r, "export"), D(".01"))
        self.assertEqual(register_kwh(self.r, "pv"), D(".02"))

    def test_gap_restart_and_isolation(self):
        sample(self.r, 0, 3600, 0)
        sample(self.r, 10, 3600, 0)
        self.assertIsNone(sample(self.r, 11, None, None))
        sample(self.r, 100, 3600, 0)
        sample(self.r, 400, 3600, 0)
        restored = {"data": self.r["data"]}
        sample(restored, 430, 3600, 0)
        self.assertTrue(restored["data"]["virtual"]["gap"])
        self.assertEqual(register_kwh(restored, "import"), D(".01"))
        other = {"data": {}}
        sample(other, 430, 3600, 0)
        self.assertEqual(register_kwh(other, "import"), 0)
