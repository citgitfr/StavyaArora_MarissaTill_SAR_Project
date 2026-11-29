"""Tests for .claude/skills/loop-judge/loop_tools.py (synthetic radar files).

Run from the repository root:  python -m unittest tests.test_loop_tools -v
"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("loop_tools", REPO / ".claude/skills/loop-judge/loop_tools.py")
lt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lt)
_spec = importlib.util.spec_from_file_location("test_forcing_tools", REPO / "tests" / "test_forcing_tools.py")
t1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t1)


class TestHistory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.base = t1.make_ds()                                   # 48 hourly steps from 2021-08-10 00:00

    def save(self, ds, name):
        p = self.tmp / name
        ds.to_netcdf(p)
        return str(p)

    def state(self, history):
        p = self.tmp / "state.json"
        p.write_text(json.dumps({"scenario": "S", "period": len(history) + 1, "t0": "2021-08-10 06:00",
                                 "period_h": 6, "history": history}), encoding="utf-8")
        return p

    def entry(self, j, radar):
        t0 = f"2021-08-10 {6 * j:02d}:00"
        t1_ = f"2021-08-10 {6 * j + 6:02d}:00"
        return {"period": j, "t_start": t0, "t_end": t1_, "choice": "fused" if radar else "model_only",
                "repair": None, "reforecast": False, "radar_file": radar}

    def test_identical_radar_is_same(self):
        old = self.save(self.base, "old.nc")
        new = self.save(self.base, "new.nc")
        r = lt.history(self.state([self.entry(1, old)]), new)
        p = r["periods"][0]
        self.assertTrue(p["same"])
        self.assertEqual((p["n_hours"], p["n_hours_period"], p["rms_diff"]), (7, 7, 0.0))
        self.assertEqual(r["summary"], {"periods_without_radar": 0, "periods_differing": 0})

    def test_scaled_radar_differs(self):
        old = self.save(self.base, "old.nc")
        new = self.save(t1.scaled(t1.scaled(self.base, "u", 1.3), "v", 1.3), "new.nc")
        p = lt.history(self.state([self.entry(1, old)]), new)["periods"][0]
        self.assertFalse(p["same"])
        self.assertAlmostEqual(p["speed_ratio"], 1.3, places=3)

    def test_missing_hours_are_not_same(self):
        old = self.save(self.base, "old.nc")
        new = self.save(self.base.isel(time=[i for i in range(48) if i != 8]), "new.nc")
        p = lt.history(self.state([self.entry(1, old)]), new)["periods"][0]
        self.assertEqual(p["n_hours"], 6)
        self.assertFalse(p["same"])

    def test_period_without_radar_reports_coverage(self):
        new = self.base.copy()
        new["u"][7] = np.nan
        r = lt.history(self.state([self.entry(1, None), self.entry(2, None)]), self.save(new, "new.nc"))
        self.assertEqual(r["summary"]["periods_without_radar"], 2)
        self.assertAlmostEqual(r["periods"][0]["new_valid_fraction"], 6 / 7, places=3)

    def test_cli_error_is_json(self):
        self.assertEqual(lt.main(["history", "--state", str(self.tmp / "none.json"), "--radar", "x.nc"]), 2)


if __name__ == "__main__":
    unittest.main()
