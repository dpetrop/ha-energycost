"""Scope, identity and optional controls across configuration changes."""
from datetime import date
from types import SimpleNamespace
from unittest import TestCase

from lifecycle import changes, payment_enabled
from tracking import missing_boundaries


def row(key, disabled=None, domain="sensor", platform="energycost"):
    return SimpleNamespace(platform=platform, domain=domain, unique_id=key,
                           entity_id=domain+".renamed", disabled_by=disabled)


class LifecycleTests(TestCase):
    def reconcile(self, rows, active=()):
        return list(changes(rows, "sensor", "test_", active, "integration"))

    def test_suspend_and_restore_keeps_custom_entity_id(self):
        self.assertEqual(self.reconcile([row("test_old")]), [("sensor.renamed", "integration")])
        self.assertEqual(self.reconcile([row("test_old", "integration")], {"test_old"}),
                         [("sensor.renamed", None)])

    def test_platform_and_owner_isolation(self):
        rows = [row("other_old"), row("test_old", domain="number"),
                row("test_old", platform="other"), row("test_active")]
        self.assertEqual(self.reconcile(rows, {"test_active"}), [])

    def test_user_disabled_and_idempotent(self):
        for who in ("user", "device", "config_entry", "hass"):
            self.assertEqual(self.reconcile([row("test_x", who)], {"test_x"}), [])
        self.assertEqual(self.reconcile([row("test_x", "integration")]), [])

    def test_payment_only_for_matching_month(self):
        cfg = {"monthly": True, "schedule": {"2027-01": {
            "ontime": {"rate": "0.12"}, "late": {"rate": "0.16"}}}}
        self.assertFalse(payment_enabled(cfg, "2026-12"))
        self.assertTrue(payment_enabled(cfg, "2027-01"))
        self.assertFalse(payment_enabled(dict(cfg, monthly=False), "2027-01"))
        self.assertFalse(payment_enabled(dict(cfg, end="2027-01-30"), "2027-01"))
        del cfg["schedule"]["2027-01"]["late"]
        self.assertFalse(payment_enabled(cfg, "2027-01"))

    def test_missing_history_cross_year_and_zero_baseline(self):
        day = date(2027, 1, 1)
        missing = missing_boundaries(day, {"2027-01-01": 0})
        self.assertEqual(missing, {"energy_yesterday": ["2026-12-31"],
                                   "energy_week": ["2026-12-28"],
                                   "energy_previous_month": ["2026-12-01"]})
        self.assertEqual(missing_boundaries(day, {})["energy_previous_month"],
                         ["2026-12-01", "2027-01-01"])
