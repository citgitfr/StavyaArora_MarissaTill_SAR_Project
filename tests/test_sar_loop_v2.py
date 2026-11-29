"""Tests for src/sar_loop_v2.py (re-forecasting). Uses the committed Lab 4 loop cases and fixtures; ~1 min.

A re-forecast with the same forcing that was used the first time must change nothing (OpenDrift runs are seeded),
and a re-forecast with different forcing must change later periods but never earlier ones.
The full reproduction of runs/results/loop_rep12 needs the gitignored repaired files; it is a command in
docs/pipeline.md, not a unit test.

Run from the repository root:  python -m unittest tests.test_sar_loop_v2 -v
"""
import importlib.util
import json
import logging
import tempfile
import unittest
import warnings
from pathlib import Path

import pandas as pd
import xarray as xr

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("sar_loop_v2", REPO / "src" / "sar_loop_v2.py")
sv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sv)
sl = sv.sl


class TestReforecast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        logging.getLogger("opendrift").setLevel(logging.ERROR)
        warnings.filterwarnings("ignore")
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cases_dir = REPO / "runs" / "cases_loop"
        mp = json.loads((cases_dir / "mapping.json").read_text(encoding="utf-8"))
        cls.cases = {i["period"]: c for c, i in mp["cases"].items() if i["scenario"] == "S1"}
        cls.scen = mp["scenarios"]["S1"]
        cls.cases_dir = cases_dir
        cls.track = sv.de.drifter_track(sl.fe.DEF_DRIFTERS, sv.de.DEF_ID, pd.Timestamp("2021-10-18"),
                                        pd.Timestamp("2021-10-28 23:00"))
        cls.clean = xr.open_dataset(sl.CLEAN).load()
        cls.forcing = sl.Forcing(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_with(self, decide):
        return sv.run_scenario("S1", self.scen, "test", decide, self.cases.__getitem__, self.cases_dir, self.forcing,
                               self.track, self.clean)

    def test_same_forcing_reforecast_changes_nothing(self):
        plain = self.run_with(lambda k: (sl.CLEAN, "clean", False))
        refc = self.run_with(lambda k: (sl.CLEAN, "clean", True))
        self.assertEqual([r["p_found_cum"] for r in plain], [r["p_found_cum"] for r in refc])
        self.assertEqual([r["reforecast"] for r in refc], [False, True, True, True])
        self.assertTrue(all(r["reforecast_radar_clean"] for r in refc[1:]))

    def test_new_forcing_changes_only_later_periods(self):
        model = self.run_with(lambda k: (None, "model_only", False))
        switch = self.run_with(lambda k: (None, "model_only", False) if k < 3 else (sl.CLEAN, "clean", k == 3))
        self.assertEqual([r["p_found_cum"] for r in model[:2]], [r["p_found_cum"] for r in switch[:2]])
        self.assertNotEqual(model[2]["pos_pred"], switch[2]["pos_pred"])
        self.assertTrue(switch[2]["reforecast"])
        self.assertIsNone(switch[1]["reforecast_radar_clean"])

    def test_seed_zero_is_default_and_other_seeds_differ(self):
        clean = lambda k: (sl.CLEAN, "clean", False)                                     # noqa: E731
        default = self.run_with(clean)
        s0 = sv.run_scenario("S1", self.scen, "test", clean, self.cases.__getitem__, self.cases_dir, self.forcing,
                             self.track, self.clean, seed=0)
        s1 = sv.run_scenario("S1", self.scen, "test", clean, self.cases.__getitem__, self.cases_dir, self.forcing,
                             self.track, self.clean, seed=1)
        self.assertEqual([r["pos_pred"] for r in default], [r["pos_pred"] for r in s0])
        self.assertNotEqual([r["pos_pred"] for r in s0], [r["pos_pred"] for r in s1])
        self.assertEqual([r["seed"] for r in s1], [1, 1, 1, 1])

    def test_seed_summary_paired_difference(self):
        rows = [{"seed": s, "scenario": c, "policy": p, "p_found_cum": v}
                for s, base in ((0, 0.5), (1, 0.7)) for c in ("A", "B")
                for p, v in (("perfect", base), ("x", base + 0.1))]
        out = sv.seed_summary(pd.DataFrame(rows), ["x", "perfect"], ["perfect"])
        self.assertAlmostEqual(out["paired"][0]["mean_diff"], 0.1)
        self.assertAlmostEqual(out["paired"][0]["se_over_seeds"], 0.0)
        self.assertEqual(out["paired"][0]["share_runs_better"], 1.0)
        self.assertAlmostEqual(out["over_seeds"][1]["mean_p_found_24h"], 0.6)


if __name__ == "__main__":
    unittest.main()
