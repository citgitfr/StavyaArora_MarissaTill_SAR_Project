"""Tests for src/spread_v2.py fitting on made-up windows (no forecasts). Run: python -m unittest tests.test_spread_v2"""
import importlib.util
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("spread_v2", REPO / "src" / "spread_v2.py")
sv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sv)


class TestSpreadV2(unittest.TestCase):
    def test_rates_disc(self):
        # sigma 0.1 m/s for 24 h -> sd 8.64 km; 50% radius 8.64 * 1.1774 = 10.17 km
        r = sv.rates([5.0, 10.0, 11.0, 30.0], 0.1, 24)
        self.assertEqual(r["in50"], 0.5)
        self.assertEqual(r["in90"], 0.75)                           # 90% radius 18.5 km

    def test_gap_speed(self):
        self.assertAlmostEqual(float(sv.gspeed(86.4)), 1.0)       # 86.4 km in 24 h = 1 m/s

    def test_disagreement_fit_finds_signal_and_constant_ignores_it(self):
        rng = np.random.default_rng(0)
        gap = rng.uniform(2, 40, 400)                              # km in 24 h
        sig_true = 0.02 + 1.0 * sv.gspeed(gap)
        miss = sig_true * 24 * 3.6 * np.hypot(*rng.normal(size=(2, 400)))   # 2-D Gaussian miss, km
        p = sv.fit(pd.DataFrame({"miss_km_24h": miss, "gap_km_24h": gap}))
        self.assertGreater(p["disagreement_b"], 0.5)
        self.assertLess(p["tune_loss_disagreement"], 0.1)

    def test_no_signal_prefers_b_zero_on_ties(self):
        miss = np.array([10.0, 20.0])
        p = sv.fit(pd.DataFrame({"miss_km_24h": miss, "gap_km_24h": [5.0, 5.0]}))
        self.assertEqual(p["disagreement_b"], 0.0)                 # equal gaps: b cannot help, smallest b wins
        self.assertEqual(p["disagreement_a"], p["constant_sigma"])

    def test_sigma_without_radar_uses_tune_median(self):
        p = {"constant_sigma": 0.1, "disagreement_a": 0.05, "disagreement_b": 2.0, "g_median_tune_m_s": 0.1}
        self.assertAlmostEqual(sv.sigma_of(p, "disagreement"), 0.25)
        self.assertAlmostEqual(sv.sigma_of(p, "constant"), 0.1)


if __name__ == "__main__":
    unittest.main()
