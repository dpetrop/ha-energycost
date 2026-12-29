"""Incomplete offline tariff rows and compatibility with older entries."""
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from billing import FIELDS, bill, plan_labels, profiles


class ManualPlanTests(unittest.TestCase):
    def draft(self, **overrides):
        row = dict.fromkeys(FIELDS, "0")
        row.update(id="example", mode="flat", provider="", plan="", valid_from="", valid_until="",
                   free_until="", discount_until="", rate="0.12", network="", municipal="")
        row.update(overrides)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "energycost.csv"
            path.write_text(";".join(FIELDS) + "\n" + ";".join(row.values()), encoding="utf-8")
            return profiles(path)["example"]

    def calculate(self, row, level):
        return bill(dict(row, level=level), date(2026, 1, 1), date(2026, 1, 30), 100)

    def test_only_selected_scope_needs_completion(self):
        row = self.draft()
        self.assertEqual(self.calculate(row, "supply")["total"], 12)
        self.assertEqual(row["network"], "")
        with self.assertRaises(ValueError):
            self.calculate(row, "regulated")
        row["network"] = "0,005"
        self.assertEqual(self.calculate(row, "regulated")["total"], Decimal("12.50"))
        with self.assertRaises(ValueError):
            self.calculate(row, "full")
        row["municipal"] = "0"
        self.assertEqual(self.calculate(row, "full")["total"], Decimal("12.50"))

    def test_blank_rate_is_not_free(self):
        with self.assertRaises(ValueError):
            self.calculate(self.draft(rate=""), "supply")
        self.assertEqual(self.calculate(self.draft(rate="0"), "supply")["total"], 0)

    def test_malformed_rate_is_not_a_blank(self):
        with self.assertRaises(ValueError):
            self.draft(rate="NaN")

    def test_old_labels_survive_without_guessing_provider(self):
        self.assertEqual(plan_labels({"contract_name": "Legacy plan"}), ("", "Legacy plan"))
        self.assertEqual(plan_labels(dict(provider="A", plan="B", contract_name="A B")), ("A", "B"))
        self.assertEqual(plan_labels(dict(provider="A", plan="B", contract_name="Edited")), ("", "Edited"))

    def test_partial_row_still_rejects_bad_known_values(self):
        for fields in ({"vat_pct": "101"}, {"discount": "0.5"}, {"mode": "progressive"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.draft(**fields)
