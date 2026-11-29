"""Pure-function tests for src/spread_calibration.py and forecast_eval.linear_spread (no OpenDrift runs)."""
import importlib.util
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "src" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sc, fe = _load("spread_calibration"), _load("forecast_eval")


class TestSpread(unittest.TestCase):
    def test_gaussian_errors_give_nominal_hit_rates(self):
        rng = np.random.default_rng(0)
        s = 0.1 * 86.4                                   # km at 24 h for sigma = 0.1 m/s
        sep = np.hypot(*rng.normal(0, s, (2, 20000)))
        r = sc.hit_rates(sep, "linear", 0.1, 24)
        self.assertAlmostEqual(r["in50"], 0.5, delta=0.01)
        self.assertAlmostEqual(r["in90"], 0.9, delta=0.01)
        self.assertAlmostEqual(sc.fit(sep, "linear", sc.SIGMAS), 0.1, delta=0.006)

    def test_random_walk_grows_with_sqrt_time(self):
        self.assertAlmostEqual(sc.sd_km("random_walk", 800, 24) / sc.sd_km("random_walk", 800, 6), 2.0)
        self.assertAlmostEqual(sc.sd_km("linear", 0.1, 24) / sc.sd_km("linear", 0.1, 6), 4.0)

    def test_linear_spread_grows_linearly_and_starts_at_zero(self):
        plon, plat = np.full((5000, 25), -121.0), np.full((5000, 25), 34.0)
        lo, la = fe.linear_spread(plon, plat, 0.1)
        self.assertTrue(np.all(lo[:, 0] == -121.0) and np.all(la[:, 0] == 34.0))
        ratio = np.std(la[:, 24]) / np.std(la[:, 12])
        self.assertAlmostEqual(ratio, 2.0, places=6)
        self.assertAlmostEqual(np.std((la[:, 24] - 34.0) * 111.195), 8.64, delta=0.3)


if __name__ == "__main__":
    unittest.main()
