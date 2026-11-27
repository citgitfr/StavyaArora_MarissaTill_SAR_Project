"""Pure-function tests for src/error_split.py, src/drifter_windows_eval.py and src/agent_value.py (no OpenDrift runs)."""
import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

REPO = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "src" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


es, dw, av = _load("error_split"), _load("drifter_windows_eval"), _load("agent_value")


class TestFit(unittest.TestCase):
    def test_recovers_windage_and_angle(self):
        rng = np.random.default_rng(1)
        w = rng.normal(0, 6, 500) + 1j * rng.normal(0, 6, 500)
        a = 0.02 * np.exp(1j * np.radians(-20))           # 2% windage, 20 deg to the right of the wind
        f = es.fit(a * w + 0.05, w)
        self.assertAlmostEqual(f["windage_pct"], 2.0, places=6)
        self.assertAlmostEqual(f["angle_deg"], -20.0, places=4)
        self.assertAlmostEqual(f["r2"], 1.0, places=6)

    def test_unrelated_residual_has_low_r2(self):
        rng = np.random.default_rng(2)
        w = rng.normal(0, 6, 2000) + 1j * rng.normal(0, 6, 2000)
        r = rng.normal(0, 0.2, 2000) + 1j * rng.normal(0, 0.2, 2000)
        self.assertLess(es.fit(r, w)["r2"], 0.01)

    def test_too_few_points(self):
        self.assertIsNone(es.fit(np.ones(5, complex), np.ones(5, complex)))


class TestAlongCross(unittest.TestCase):
    def test_split(self):
        al, cr = dw.along_cross(3.0, 4.0, 10.0, 0.0)     # wind toward east
        self.assertAlmostEqual(al, 3.0)
        self.assertAlmostEqual(cr, 4.0)                   # north is left of an eastward wind
        self.assertTrue(np.isnan(dw.along_cross(1.0, 1.0, 0.0, 0.0)[0]))


class TestEscalationClass(unittest.TestCase):
    def row(self, **k):
        base = dict(needs_escalation=False, choice="fused", silent_error=False, false_alarm=False)
        return SimpleNamespace(**{**base, **k})

    def test_classes(self):
        self.assertEqual(av.esc_class(self.row(needs_escalation=True, choice="escalate")), "needed_escalated")
        self.assertEqual(av.esc_class(self.row(needs_escalation=True, choice="model_only")), "needed_missed")
        self.assertEqual(av.esc_class(self.row(choice="escalate")), "unneeded_escalated")
        self.assertEqual(av.esc_class(self.row(silent_error=True)), "silent_error")
        self.assertEqual(av.esc_class(self.row(false_alarm=True, choice="model_only")), "false_alarm")
        self.assertEqual(av.esc_class(self.row()), "ok")


if __name__ == "__main__":
    unittest.main()
