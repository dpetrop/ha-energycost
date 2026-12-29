"""Synthetic closed-bill tests only."""
from datetime import date
from decimal import Decimal as D
from pathlib import Path
import unittest

from billing import bands, bill, profiles, statement


class StatementTests(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "energycost.csv"
        self.p = dict(profiles(path)["demo"], level="full", end="2026-01-30",
                      discount="0", reconcile=True, low_yko1="0.01",
                      low_yko2="0.02", low_yko3="0.03")

    def calculate(self, **kwargs):
        p = {**self.p, **kwargs}
        result = bill(p, date(2026, 1, 1), date(2026, 1, 30), 910, 510)
        statement(p, result)
        return result

    def test_separate_bands(self):
        r = self.calculate()
        self.assertEqual([r["low_yko1"], r["low_yko2"], r["low_yko3"]], [4, 2, D("0.30")])
        self.assertEqual(r["yko2"] + r["yko3"], 0)
        self.assertEqual(bands(D(100), D(1), True), (13, 4, 83))

    def test_segments(self):
        r = self.calculate(segments="15;100;0,2;200;0\n15;300;0.1;310;0.05")
        self.assertEqual(r["energy_cost"], D("65.50"))

    def test_reject_bad_segments(self):
        for rows in ("29;400;1;510;0", "30;401;1;509;0", "30;400;1;510", "30;400;-1;510;0"):
            with self.assertRaises(ValueError):
                self.calculate(segments=rows)
        with self.assertRaises(ValueError):
            self.calculate(segments="30;400;1;510;0", discount="0.01")

    def test_final_credit(self):
        base = self.calculate()
        r = self.calculate(kind="final", deposit="20", refund="30", advance="12",
                           balance="-4", adjustment="2", misc="1", actual_payable="-5")
        self.assertEqual(r["total"], base["total"] + 1)
        self.assertEqual(r["payable"], r["total"] - 24)
        self.assertEqual(r["payable_difference"], r["payable"] + 5)
        with self.assertRaises(ValueError):
            self.calculate(refund="-1")

    def test_opt_out(self):
        self.assertNotIn("payable", self.calculate(reconcile=False))
        self.assertNotIn("payable", self.calculate(end=""))

    def test_vat(self):
        for pct in ("1", "3", "7", "11"):
            before = self.calculate(vat_pct=pct)
            after = self.calculate(vat_pct=pct, vat_round="nearest")
            self.assertIn(after["total"] - before["total"], (0, D("0.01")))

    def test_dated_changes(self):
        r = self.calculate(changes="2026-01-11;rate=0,15;fixed=6\n2026-01-21;fixed=9",
                           rate="0.12", fixed="3")
        self.assertEqual(r["fixed"], 6)
        self.assertEqual(r["energy"], 56)
        self.assertEqual(r["reduced"], self.calculate()["reduced"])

    def test_boundary_dates(self):
        r = self.calculate(changes="2026-01-01;network=0;capacity=0\n2026-01-30;network=0.03")
        self.assertEqual(r["network"], D("0.91"))
        self.assertEqual(r["capacity"], 0)

    def test_combined_rounding(self):
        kwargs = dict(transmission="0.000005", network="0.000005", capacity="0")
        separate = self.calculate(**kwargs)
        combined = self.calculate(grid_round="combined", **kwargs)
        self.assertEqual(combined["grid_rounding"], D("0.01"))
        self.assertEqual(combined["regulated"], separate["regulated"] + D("0.01"))

    def test_incompatible_changes(self):
        for text in ("2026-01-31;rate=1", "2026-01-02;rate=1;rate=2",
                     "2026-01-03;rate=1\n2026-01-02;rate=0", "2026-01-01;bad=2",
                     "2026-01-10;capacity=-1", "2026-01-10;network",
                     "2026-01-10;rate=1\n2026-01-10;capacity=2"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.calculate(changes=text)
        with self.assertRaises(ValueError):
            self.calculate(changes="2026-01-01;rate=1", segments="30;400;1;510;0")
        with self.assertRaises(ValueError):
            self.calculate(changes="2026-01-01;fixed=3", end="")
