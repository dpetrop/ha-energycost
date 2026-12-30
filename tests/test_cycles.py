"""Synthetic meter traces. No HA connection or customer data."""
import json
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal as D

from billing import GRID, OTHER, bill
from cycles import KEYS, advance, compute, enabled, export_csv, next_cycle, prices, closing_day, forecast_cost


def plan(**kw):
    p = dict.fromkeys(GRID + OTHER, "0")
    p.update(start="2026-12-01", opening="0", cycle="calendar", monthly=True,
             level="supply", mode="threshold", rate="0.145", upper_rate="0.172",
             fixed="5", threshold="200", reduced_rate="0.1", basis="days30",
             discount="0", service="0", retention="6")
    p.update(kw)
    return p


def rates(p, **kw):
    return {**{k: p[k] for k in KEYS}, **kw}


def step(p, data, instant, total, low=0):
    return advance(p, data, datetime.fromisoformat(instant), D(total), D(low))


class CycleTests(unittest.TestCase):
    def test_examples(self):
        day = date(2026, 1, 1)
        for days, kwh, amount in [(30, 150, "26.75"), (30, 250, "48"), (45, 300, "51")]:
            result = bill(plan(), day, day+timedelta(days=days-1), kwh)
            self.assertEqual(result["total"], D(amount))
        self.assertEqual(bill(plan(basis="period"), day, day+timedelta(days=44), 300)["total"], D("59.10"))

    def test_limits(self):
        for days in (28, 29, 30, 31, 45):
            day = date(2026, 1, 1)
            p = plan(rate="1", upper_rate="2", threshold="300")
            end = day+timedelta(days=days-1)
            self.assertEqual(bill(p, day, end, days*10+20, 20)["energy"], 10*days)
            self.assertEqual(bill(p, day, end, days*10+21, 20)["energy"], (10*days+1)*2)
            p["mode"] = "progressive"
            self.assertEqual(bill(p, day, end, days*10+1)["energy"], 10*days+2)

    def test_custom(self):
        for y, days in [(2028, 29), (2027, 28)]:
            p = plan(cycle="custom", cycle_day="31")
            end = next_cycle(p, date(y, 1, 31))
            self.assertEqual(end, date(y, 2, days))
            self.assertEqual(next_cycle(p, end), date(y, 3, 31))
        self.assertFalse(enabled({"start": "2026-01-01"}))
        self.assertIsNone(next_cycle({}, date.today()))

    def test_restart(self):
        p, data = plan(), {}
        p["schedule"] = {"2027-01": rates(p, rate="0.3")}
        before = step(p, data, "2026-12-31T23:59", 150, 15)
        data = json.loads(json.dumps(data))
        after = step(p, data, "2027-01-01T00:00", 153, 16)
        self.assertEqual(after[3:], (3, 1))
        self.assertEqual(after[2][0]["rate"], "0.3")
        self.assertEqual(data["bills"][0]["charges"]["total"], str(compute(p, before[2])["total"]))
        step(p, data, "2027-01-01T00:01", 154, 16)
        self.assertEqual(len(data["bills"]), 1)
        self.assertIn("135,15,0.145", export_csv(data["bills"]))

    def test_two_months_one_bill(self):
        p, data = plan(start="2026-12-15", cycle="custom", cycle_day="15", level="full",
                       zone="meter", low_yko1="0", low_yko2="0", low_yko3="0", vat_pct="6"), {}
        p["schedule"] = {"2027-01": rates(p, rate="0.3", reduced_rate="0.2", fixed="8")}
        step(p, data, "2026-12-31T23:59", 40, 10)
        step(p, data, "2027-01-01T00:00", 40, 10)
        parts = step(p, data, "2027-01-14T23:59", 110, 30)[2]
        result = compute(p, parts)
        self.assertEqual(result["energy"], D("19.35"))
        self.assertEqual(result["reduced"], 5)
        self.assertEqual(result["fixed"], D("6.57"))
        self.assertEqual(result["total"], D("32.77"))
        step(p, data, "2027-01-15T00:00", 110, 30)
        self.assertEqual(len(data["bills"][0]["rows"]), 2)

    def test_missing_and_late(self):
        p, data = plan(fallback="unavailable"), {}
        step(p, data, "2026-12-31T23:55", 10)
        rows = step(p, data, "2027-01-01T00:00", 12)[2]
        self.assertFalse(compute(p, rows))
        p["schedule"] = {"2027-01": rates(p, rate="0")}
        rows = step(p, data, "2027-01-01T00:01", 12)[2]
        self.assertEqual(compute(p, rows)["energy"], 0)
        self.assertEqual(data["bills"][0]["rows"][0]["rate"], "0.145")

    def test_missing_boundary(self):
        for instant in ["2027-01-01T00:14", "2027-01-02T00:00"]:
            data = {}
            step(plan(), data, "2026-12-31T23:56", 10)
            with self.assertRaises(ValueError):
                step(plan(), data, instant, 20)
            self.assertFalse(data["bills"])

    def test_fallback(self):
        p = plan()
        day = date(2027, 3, 1)
        self.assertEqual(prices(p, day)["status"], "previous")
        p["fallback"] = "average"
        self.assertEqual(prices(p, day)["status"], "missing")
        p["schedule"] = {"2027-01": rates(p, rate="0.1"), "2027-02": rates(p, rate="0.205")}
        self.assertEqual(D(prices(p, day)["rate"]), D("0.15"))

    def test_calendar_tiers(self):
        p, data = plan(cycle="manual", basis="calendar", monthly=False), {}
        step(p, data, "2026-12-31T23:59", 150)
        rows = step(p, data, "2027-01-01T00:00", 300)[2]
        self.assertEqual(compute(p, rows)["energy"], D("43.50"))
        self.assertEqual(compute(dict(p, basis="period"), rows)["energy"], D("51.60"))

    def test_retention(self):
        p, data = plan(retention="1"), {}
        for stamp in ("2026-12-31T23:59", "2027-01-01T00:00", "2027-01-31T23:59", "2027-02-01T00:00"):
            step(p, data, stamp, 50)
        self.assertEqual([x["start"] for x in data["bills"]], ["2027-01-01"])

    def test_revision(self):
        from cycles import revise
        p, data = plan(), {}
        step(p, data, "2026-12-31T23:59", 150)
        step(p, data, "2027-01-01T00:00", 151)
        item = data["bills"][0]
        amount = item["charges"]["total"]
        revise(item, "2026-12", rates(p, rate="0.11"))
        self.assertEqual(item["original"]["charges"]["total"], amount)
        self.assertEqual(item["charges"]["energy"], "16.50")
        self.assertIn(amount, export_csv([item]))

    def test_payment(self):
        p, data = plan(), {}
        p["schedule"] = {"2026-12": rates(p, paid=True, ontime={"rate":"0.145"}, late={"rate":"0.3"})}
        step(p, data, "2026-12-31T23:58", 10)
        data["cycle_state"]["payment"] = {"2026-12": False}
        self.assertEqual(step(p, data, "2026-12-31T23:59", 10)[2][0]["rate"], "0.3")
        step(p, data, "2027-01-01T00:00", 10)
        self.assertEqual(data["bills"][0]["charges"]["energy"], "3.00")
        self.assertEqual(step(p, data, "2027-01-01T00:01", 11)[2][0]["rate"], "0.3")

    def test_dual_reset(self):
        p, data = plan(), {}
        step(p, data, "2026-12-31T23:59", 150, 25)
        with self.assertRaises(ValueError):
            step(p, data, "2027-01-01T00:00", 151, 24)

    def test_optional_last_day(self):
        for raw in ("", "  ", None):
            self.assertEqual(next_cycle(plan(billing_day=closing_day(raw)), date(2026, 12, 23)),
                             date(2027, 1, 1))
        for raw in ("0", "32", "-1", "1.5", "22/12", "022"):
            with self.assertRaises(ValueError):
                closing_day(raw)
        self.assertEqual(closing_day(" 02 "), "2")

    def test_bill_close_inclusive(self):
        p = plan(billing_day="22")
        for day in (date(2026, 11, 23), date(2026, 12, 1), date(2026, 12, 22)):
            self.assertEqual(next_cycle(p, day), date(2026, 12, 23))
        self.assertEqual(next_cycle(p, date(2026, 12, 23)), date(2027, 1, 23))

    def test_short_month_clamp(self):
        for last in ("29", "30", "31"):
            for year in (2027, 2028):
                p = plan(billing_day=last)
                self.assertEqual(next_cycle(p, date(year, 2, 1)), date(year, 3, 1))
                self.assertEqual(next_cycle(p, date(year, 3, 1)), date(year, 3, int(last))+timedelta(days=1))

    def test_fixed_opening_before_current_month(self):
        p = plan(start="2026-11-23", billing_day="22", monthly=False, mode="flat")
        data = {}
        start, edge, rows, used, low = step(p, data, "2026-12-22T23:59", 300, 60)
        self.assertEqual((start, edge, used, low), (date(2026,11,23), date(2026,12,23),300,60))
        self.assertEqual(compute(p, rows)["total"], D("45.80"))
        new = step(p, data, "2026-12-23T00:00", 301, 60)
        self.assertEqual(new[3:], (1,0))
        self.assertEqual(data["bills"][0]["end"], "2026-12-22")
        with self.assertRaises(ValueError):
            step(dict(p, monthly=True), {}, "2026-12-10T12:00", 100, 25)

    def test_forecast_splits_only_future_energy(self):
        p = plan(start="2026-11-23", billing_day="22", mode="flat", rate="0.1", fixed="0")
        p["schedule"] = {"2026-12": rates(p, rate="0.2", reduced_rate="0.05")}
        data = {}
        now = datetime(2026,11,27,12)
        rows = step(p,data,now.isoformat(),45,9)[2]
        original = json.dumps(data)
        # 8 days at 8 normal + 2 reduced, then 22 at the new prices.
        self.assertEqual(forecast_cost(p,rows,now,date(2026,12,22),D(255),D(51)),(D("45.40"),"confirmed"))
        self.assertEqual(json.dumps(data),original)
        self.assertEqual(rows[0]["end"],"2026-11-27")
        step(p,data,"2026-11-30T23:59",100,20)
        step(p,data,"2026-12-01T00:00",100,20)
        rows = step(p,data,"2026-12-10T00:00",170,30)[2]
        amount,status=forecast_cost(p,rows,datetime(2026,12,10),date(2026,12,22),D(130),D(30))
        self.assertEqual((amount,status),(D("44"),"confirmed"))

    def test_future_rate_status(self):
        p = plan(start="2026-12-23", billing_day="22")
        now = datetime(2026,12,29)
        rows = step(p,{},now.isoformat(),60)[2]
        args=(rows,now,date(2027,1,22),D(250),D(0))
        self.assertEqual(forecast_cost(p,*args)[1],"estimated_rates")
        self.assertEqual(forecast_cost(dict(p,fallback="unavailable"),*args),(None,"missing_rates"))
