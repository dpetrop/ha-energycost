"""Synthetic automatic zone regression tests."""
import json
import unittest
from datetime import datetime, date
from decimal import Decimal as D
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from billing import bill, profiles
from dual import reduced_at, reduced_usage, split, predict_low
from pathlib import Path


class DualTests(unittest.TestCase):
    def setUp(self):
        try:
            self.tz = ZoneInfo("Europe/Athens")
        except ZoneInfoNotFoundError:
            self.skipTest("Requires IANA tzdata")
        self.start = datetime(2026, 12, 1, 12, 0, tzinfo=self.tz)
        self.p = dict(zone="deddie", zone_seed="1", zone_total="10",
                      start="2026-12-01", opening="100", unit="kWh",
                      zone_epoch=int(self.start.timestamp()))

    def test_no_timezone_loading_in_callbacks(self):
        """Keep time zone file access out of setup and meter callbacks."""
        import ast

        root = Path(__file__).resolve().parents[1] / "custom_components" / "energycost"
        for name in ("switch.py", "live.py", "dual.py"):
            module = ast.parse((root / name).read_text(encoding="utf-8"))
            for fn in ast.walk(module):
                if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    for call in ast.walk(fn):
                        if isinstance(call, ast.Call):
                            self.assertNotIn(ast.unparse(call.func).split(".")[-1],
                                             {"ZoneInfo"}, f"{name}:{call.lineno}")

    def test_schedule(self):
        for month in range(1, 13):
            summer = 4 <= month <= 10
            expected = {2,3,11,12,13,14} if summer else {2,3,4,12,13,14}
            self.assertEqual({h for h in range(24) if reduced_at(self.start.replace(month=month,hour=h))}, expected)

    def test_boundary_and_gap(self):
        t = self.p["zone_epoch"]
        self.assertEqual(split(t-300, t+300, D(1)), D("0.5"))
        self.assertEqual(split(t-60, t, D(5)), 0)
        self.assertEqual(split(t, t+1, D(5)), 5)
        for a,b in [(t-800,t+200),(t,t-1),(t,t+86401)]:
            with self.assertRaises(ValueError):
                split(a,b,D(1))

    def test_dst(self):
        for month, day in [(3,29),(10,25)]:
            t = int(self.start.replace(month=month,day=day,hour=2).timestamp())
            self.assertEqual(split(t,t+7200,D(2)),2)

    def test_keep_on_restart_and_edit(self):
        data = {}
        now = self.start.replace(minute=1)
        self.assertEqual(reduced_usage(self.p,data,now,D(11)),2)
        data = json.loads(json.dumps(data))
        self.assertEqual(reduced_usage(dict(self.p,rate="0.5"),data,now,D(11)),2)
        self.assertEqual(reduced_usage(self.p,data,now,D(12)),3)

    def test_gap_requires_correction(self):
        data = {}
        now = self.start.replace(hour=17)
        for _ in range(2):
            with self.assertRaises(ValueError):
                reduced_usage(self.p,data,now,D(11))
        new = dict(self.p, zone_seed="2",zone_epoch=int(now.timestamp()),zone_total="11")
        self.assertEqual(reduced_usage(new,data,now,D(11)),2)

    def test_meter_skew_and_reset(self):
        p = dict(self.p, zone="meter")
        data = {}
        for total,reading in [(1,3),(2,3),(2,2),(4,4)]:
            if total == 2 and reading == 3:
                self.assertEqual(reduced_usage(p,data,self.start,D(total),D(reading)),2)
            else:
                with self.assertRaises(ValueError):
                    reduced_usage(p,data,self.start,D(total),D(reading))

    def test_forecast(self):
        self.assertIsNone(predict_low(0,0,D(100)))
        self.assertEqual(predict_low(D(20),D(5),D(100)),25)

    def test_full_threshold(self):
        p = profiles(Path("examples/energycost.csv"))["demo"]
        p.update(zone="deddie",level="full",mode="threshold",threshold="200",rate="0.1",
                 upper_rate="0.2",reduced_rate="0.05",discount="0",service="0",
                 low_yko1="0.0069",low_yko2="0.015",low_yko3="0.03")
        for total,normal in [(300,20),(301,D("40.2"))]:
            v=bill(p,date(2026,12,1),date(2026,12,29),total,100)
            self.assertEqual(v["energy"],normal)
            self.assertEqual(v["reduced"],5)
            self.assertEqual(v["low_yko1"],D("0.69"))
            self.assertEqual(v["supply"]+v["regulated"]+v["other"],v["total"])
    def test_bad_numeric_inputs(self):
        from billing import number
        for raw in ["nan", "Infinity", "-1", "1e90", "9"*100000, D("1e999999")]:
            with self.assertRaises(ValueError):
                number(raw)

    def test_oversize_inputs(self):
        from tracking import tree
        from solar import windows
        with self.assertRaises(ValueError):
            tree("sensor.main", "sensor.child;main;1" + " " * 33000)
        with self.assertRaises(ValueError):
            windows("*;12:00;13:00;0;0" + " " * 17000)
