"""Synthetic storage and net metering ledgers. No device identifiers."""
from datetime import datetime, timedelta
from decimal import Decimal as D
from types import SimpleNamespace
from unittest import TestCase

from battery import read, track
from solar import balance
from solar_cycles import update_solar
from test_cycles import plan
from cycles import export_csv
from billing import statement


def state(value, unit="kWh"):
    return SimpleNamespace(state=str(value), attributes={
        "unit_of_measurement": unit, "state_class": "total_increasing",
        "device_class": "power" if unit in ("W", "kW") else "energy"})


class StorageTests(TestCase):
    def setUp(self):
        self.runtime = {"data": {}}
        self.when = datetime(2026, 12, 31, 23, 59)
        self.cfg = dict(point="dc", charge="in", discharge="out",
                        charge_start="100", discharge_start="100")
        self.sources = {"in": state(108000, "Wh"), "out": state(107)}

    def sample(self, seconds=0):
        now = self.when + timedelta(seconds=seconds)
        values = balance(D(5), D(2), D(20), "net_metering", D(1), D(0))
        info = {}
        track(self.cfg, self.runtime, now, now.date().isoformat(), self.sources.get, values, info)
        self.assertEqual(values["billable_energy"], 2)
        return values, info

    def test_ac_dc_and_boundary(self):
        self.assertEqual(self.sample()[0]["site_consumption"], 22)
        self.sources.update({"in": state(110), "out": state(108)})
        v, _ = self.sample(61)
        self.assertEqual((v["battery_charge"], v["battery_discharge"]), (2,1))
        self.cfg["point"] = "ac"
        self.assertEqual(self.sample()[0]["site_consumption"], 23)

    def test_reset_missing_bad_units(self):
        self.sample()
        self.sources["in"] = state(104)
        v, i = self.sample(5)
        self.assertNotIn("site_consumption", v)
        self.assertEqual(i["battery_status"], "check_battery")
        self.sources.clear()
        self.assertNotIn("battery_charge", self.sample(6)[0])
        for bad in (None, state("unknown"), state(5, "W"), state(-1)):
            with self.assertRaises(ValueError):
                read(bad)

    def test_power_sign_and_gaps(self):
        self.cfg = dict(point="dc", power="w", direction="charge",
                        charge_start="0", discharge_start="0")
        self.sources["w"] = state(3.6, "kW")
        self.sample()
        self.sources["w"] = state(-1800,"W")
        self.assertEqual(self.sample(10)[0]["battery_charge"], D("0.01"))
        self.assertEqual(self.sample(20)[0]["battery_discharge"], D("0.005"))
        self.assertNotIn("site_consumption", self.sample(180)[0])
        self.cfg["direction"] = "discharge"
        self.sample(181)
        self.assertEqual(self.sample(191)[0]["battery_charge"], D("0.005"))
        self.runtime.pop("storage_sample")
        self.assertEqual(self.sample(192)[1]["battery_status"], "check_battery")

    def test_dc_export_can_exceed_raw_generation(self):
        v = balance(D(2), D(5), D(1), "net_metering", D(0), D(0), dc=True)
        self.assertEqual(v["credit_kwh"], 3)
        self.assertNotIn("site_consumption", v)

    def test_previous_and_new_credit(self):
        p = plan(monthly=False, mode="flat", scheme="net_metering", credit="40",
                 export_kwh="0", pv_kwh="0", carry_credit=True)
        data = {}
        for sec, flows, expected in [(0,(50,80,120),(30,0,70,0)),
                                     (60,(153,100,170),(0,70,0,13))]:
            v = {}
            update_solar(p, data, self.when+timedelta(seconds=sec),
                         tuple(map(D,flows)), D(0), v, {})
            self.assertEqual(tuple(v[k] for k in ("period_surplus","credit_used",
                             "credit_kwh","billable_energy")),expected)
        self.assertIn("credit_used_kwh",export_csv(data["bills"]))

    def test_net_advance_changes_payable_only(self):
        p = dict(level="full", end="2026-12-31", reconcile=True, advance="20",
                 vat_pct="6", vat_round="nearest")
        v = dict(energy=D(30), reduced=0, discount=0, supply=D(30), regulated=D(19),
                 excise=D(1), vat=D(3), total=D(53))
        statement(p,v)
        self.assertEqual(v["payable"],33)
        statement(dict(p,advance_net=True),v)
        self.assertEqual((v["payable"],v["total"],v["advance_vat"]),(D("31.80"),53,D("1.20")))
        with self.assertRaises(ValueError):
            statement(dict(p,advance_net=True,advance="0"),v)
