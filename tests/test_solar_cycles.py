"""Synchronized PV traces, monthly carry and forecasts, no customer data."""
import json
from datetime import datetime, timedelta
from decimal import Decimal as D
from unittest import TestCase

from cycles import export_csv
from solar_cycles import update_solar, correct
from test_cycles import plan


class SolarCycleTests(TestCase):
    def setUp(self):
        self.p = plan(scheme="net_metering", monthly=False, mode="flat", credit="10",
                      export_kwh="0", pv_kwh="0", carry_credit=True, fixed="0", rate="0.1")
        self.data = {}

    def step(self, stamp, readings):
        if isinstance(stamp, str):
            stamp = datetime.fromisoformat(stamp)
        values, info = {}, {}
        update_solar(self.p, self.data, stamp, tuple(map(D, readings)), D(0), values, info)
        return values, info

    def test_rollover_restart_correction(self):
        self.step("2026-12-31T23:59", (500,800,900))
        v,i = self.step("2027-01-01T00:00", (502,800,900))
        self.assertEqual((v["grid_import"], v["credit_kwh"]), (2,308))
        self.assertEqual(i["opening_credit"], "310")
        self.data = json.loads(json.dumps(self.data))
        self.step("2027-01-01T00:01", (502,800,900))
        self.assertEqual(len(self.data["bills"]),1)
        correct(self.data["solar_cycle"], "2027-01-01", "30")
        with self.assertRaises(ValueError):
            correct(self.data["solar_cycle"], "2026-12-01", "10")
        v,_ = self.step("2027-01-01T00:02", (550,800,900))
        self.assertEqual(v["billable_energy"],20)
        self.assertIn("credit_in_kwh", export_csv(self.data["bills"]))

    def test_settlement_and_custom_day(self):
        self.p.update(billing_day="22", settlement_date="2026-12-15")
        self.step("2026-12-15T23:59",(5,10,20))
        v,i = self.step("2026-12-16T00:01",(7,10,21))
        self.assertTrue(self.data["bills"][0]["settlement"])
        self.assertEqual((i["opening_credit"],i["expected_end"],v["billable_energy"]),("0","2026-12-22",2))

    def test_no_carry(self):
        self.p["carry_credit"]=False
        self.step("2026-12-31T23:59",(10,20,30))
        _,i=self.step("2027-01-01T00:01",(11,20,30))
        self.assertEqual(i["opening_credit"],"0")

    def test_missing_boundary_or_reset(self):
        self.step("2026-12-31T23:30",(5,10,20))
        with self.assertRaisesRegex(ValueError,"Missing midnight"):
            self.step("2027-01-01T00:02",(9,12,25))
        self.assertFalse(self.data.get("bills"))
        with self.assertRaisesRegex(ValueError,"reset"):
            self.step("2027-01-01T00:03",(9,1,25))

    def test_manual(self):
        self.p.update(cycle="manual",cycle_end="2027-01-15")
        self.step("2026-12-31T23:59",(100,5,20))
        v,i=self.step("2027-01-01T00:01",(105,10,30))
        self.assertEqual((v["billable_energy"],i["expected_end"]),(85,"2027-01-15"))
        self.assertFalse(self.data.get("bills"))

    def trace(self, days):
        now=datetime(2026,12,1)
        for n in range(144*days+1):
            # Previous sample at 23:50 is the last register before midnight.
            v,i=self.step(now+timedelta(minutes=10*n), (10*(n//144),4*(n//144),7*(n//144)))
        return v,i

    def test_independent_forecast(self):
        v,i=self.trace(4)
        self.assertEqual(i["profile_days"],3)
        self.assertEqual(v["forecast_quality"],"preliminary")
        self.assertEqual(v["forecast_grid_import"],310)
        self.assertEqual(v["forecast_grid_export"],124)
        self.assertEqual(v["forecast_production"],217)
        self.assertEqual(v["forecast_billable_energy"],176)
        self.assertEqual(v["forecast_bill"],D("17.60"))
        self.assertEqual(self.data["solar_cycle"]["credit"],"10")

    def test_net_billing(self):
        self.p.update(scheme="net_billing",sell_rate="0.05",credit="0",forecast="weighted")
        v,_=self.trace(8)
        self.assertEqual(v["forecast_bill"],D("24.80"))
        self.assertNotIn("forecast_credit_kwh",v)
        self.assertEqual(v["forecast_month_cost"],D("31.00"))

    def test_short_history(self):
        self.p.update(forecast="rolling")
        v,_=self.trace(4)
        self.assertNotIn("forecast_bill",v)
        self.assertEqual(v["forecast_quality"],"insufficient_history")

    def test_expired_surplus_forecast(self):
        self.p.update(credit="1000", settlement_date="2026-12-10")
        v,i=self.trace(4)
        self.assertEqual(v["forecast_credit_kwh"],0)
        self.assertEqual(v["credit_kwh"],976)
        self.assertNotIn("forecast_month_cost",v)

    def test_short_month_and_retention(self):
        self.p.update(start="2028-02-01",billing_day="31",retention="1")
        self.data["bills"]=[{"end":"2027-01-31"}]
        self.step("2028-02-29T23:59",(5,10,20))
        _,i=self.step("2028-03-01T00:01",(7,10,21))
        self.assertEqual(len(self.data["bills"]),1)
        self.assertEqual(i["opening_credit"],"15")
        self.assertEqual(i["expected_end"],"2028-03-31")

    def test_missing_source_excludes_day(self):
        self.trace(3)
        self.data["solar_cycle"]["gap"]=True
        self.step("2026-12-04T00:02",(30,12,21))
        self.assertTrue(self.data["solar_cycle"]["partial"])
