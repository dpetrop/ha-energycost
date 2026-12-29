from datetime import date
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from billing import bill, profiles

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "energycost.csv"
START, END = date(2026, 1, 1), date(2026, 1, 30)


class BillingTests(unittest.TestCase):
    def setUp(self):
        rows = profiles(EXAMPLE)
        self.flat = dict(rows["demo"], level="full")
        self.steps = dict(rows["demo_steps"], level="supply")

    def test_supply(self):
        result = bill(self.flat, START, END, 600)
        self.assertEqual(result["supply"], D("73.45"))
        self.assertEqual(result["regulated"], D("49.36"))
        self.assertEqual(result["total"], result["supply"] + result["regulated"] + result["other"])

    def test_tiers(self):
        self.assertEqual(bill(self.steps, START, END, 600)["total"], 65)
        self.steps["mode"] = "threshold"
        self.assertEqual(bill(self.steps, START, END, 500)["total"], 50)
        self.assertEqual(bill(self.steps, START, END, 600)["total"], 90)

    def test_yko_boundaries(self):
        for usage, second, third in [(400, 0, 0), (500, 5, 0), (600, 5, D("8.50"))]:
            result = bill(self.flat, START, END, usage)
            self.assertEqual((result["yko2"], result["yko3"]), (second, third))

    def test_reduced(self):
        self.assertEqual(bill(self.steps, START, END, 600, 100)["total"], 58)
        with self.assertRaises(ValueError):
            bill(self.flat, START, END, 600, 100)

    def test_zero_usage(self):
        self.assertEqual(bill(self.flat, START, END, 0)["supply"], D("4.45"))

    def test_waiver(self):
        self.flat["free_until"] = "2026-01-15"
        self.assertEqual(bill(self.flat, START, END, 0)["free_service"], D("-0.48"))

    def test_partial_discount(self):
        self.flat["discount_until"] = "2026-01-10"
        with self.assertRaises(ValueError):
            bill(self.flat, START, END, 600)
        self.flat["discount_kwh"] = "100"
        self.assertEqual(bill(self.flat, START, END, 600)["discount"], D("-2.70"))

    def test_invalid(self):
        for key, value in [("discount", "1"), ("rate", "NaN"), ("vat_pct", "101"),
                           ("valid_until", "2026-01-29"), ("kva", "-1")]:
            with self.assertRaises(ValueError):
                bill({**self.flat, key: value}, START, END, 5)

    def test_csv(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "sample.csv"
            head, demo, _ = EXAMPLE.read_text(encoding="utf-8-sig").splitlines()
            path.write_text(head + "\n" + demo.replace("0.142", "0,142"), encoding="utf-8-sig")
            self.assertEqual(bill(dict(profiles(path)["demo"], level="supply"), START, END, 100)["energy"], D("14.20"))
            for content in [head+"\n"+demo+"\n"+demo, "bad", head+"\nshort"]:
                path.write_text(content, encoding="utf-8")
                with self.assertRaises(ValueError):
                    profiles(path)

    def test_regulated_scope(self):
        result = bill(dict(self.flat, level="regulated"), START, END, 100)
        self.assertNotIn("vat", result)
        self.assertEqual(result["total"], result["supply"] + result["regulated"])
