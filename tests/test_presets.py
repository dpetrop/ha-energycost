"""Local templates must not replace another month's prices or site settings."""
import json
from unittest import TestCase
from unittest.mock import Mock

from presets import load_catalog, matches, preset


class PresetTests(TestCase):
    def setUp(self):
        self.plans = load_catalog()
        self.green = self.plans["dei-g1-202612-both"]

    def test_filters(self):
        found = matches(self.plans, "residential", "ΔΕΗ", "green")
        self.assertIn(self.green["id"], found)
        self.assertTrue(all(i["color"] == "green" for i in found.values()))
        self.assertNotIn(self.green["id"], matches(self.plans, "business", "*", "*"))

    def test_prices(self):
        p = preset(self.green, "2026-12-01", dual=True)
        self.assertEqual(p["rate"], "0.16901")
        self.assertEqual(p["discount"], "0")
        self.assertFalse({"meter", "municipal", "opening", "zone"} & p.keys())
        for start, end in [("2026-12-21", "2027-01-03"), ("2027-01-01", "")]:
            p = preset(self.green, start, end, True)
            for k in ("rate", "fixed", "reduced_rate", "upper_rate"):
                self.assertEqual(p[k], "")
        blue = self.plans["dei-online-1226"]
        self.assertEqual(preset(blue, "2027-01-01")["rate"], blue["rate"])

    def test_reject_bad_templates(self):
        doc = dict(schema_version=1, checked="2026-12-01", plans=[self.green],
                   units=dict(energy="EUR/kWh", fixed="EUR/30 days", threshold="kWh"))
        for change in [dict(units={}), dict(plans=[self.green]*2), *[
                dict(plans=[{**self.green, **bad}]) for bad in
                [dict(rate="-1"), dict(month=None), dict(source="file:///test"),
                 dict(meter="sensor.fake"), dict(threshold="0"), dict(month="2026-13")]]]:
            path = Mock()
            path.read_bytes.return_value = json.dumps({**doc, **change}).encode()
            with self.assertRaises(ValueError):
                load_catalog(path)
