import unittest
from decimal import Decimal
from catalog import validate_rows


def sample(price):
    return ["Demo", "2026", "12", "Plan", "5", price] + [""] * 6


class CatalogTests(unittest.TestCase):
    def test_tiers_preserved(self):
        rows = [sample("0,1234"), sample("Η τιμή δεν είναι ακόμα γνωστή")]
        first, second = validate_rows(rows, 2026, 12)
        self.assertEqual(first[3], Decimal("0.1234"))
        self.assertEqual(second[2:], ("pending", None))

    def test_zero_needs_review(self):
        self.assertEqual(validate_rows([sample("0")], 2026, 12)[0][2], "review_zero")

    def test_invalid_batches(self):
        for rows in ([], [["short"]], [sample("0.14"), sample("NaN")], [sample("")]):
            with self.assertRaises(ValueError):
                validate_rows(rows, 2026, 12)

    def test_wrong_month(self):
        with self.assertRaises(ValueError):
            validate_rows([sample("0.12")], 2026, 11)
