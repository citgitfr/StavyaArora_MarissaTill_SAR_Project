"""Tests for src/baseline_v2.py: the v2 escalation rules on top of the frozen v1 rule table.

Rule tests replace v1.decide and check_model with stubs (no files). Two end-to-end tests run the real tools on
synthetic copies of the fixtures: the clean pair, and the model multiplied by 100. Mechanics only; never tuned
against runs/cases* or heldout/.

Run from the repository root:  python -m unittest tests.test_baseline_v2 -v
"""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import xarray as xr

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("baseline_v2", REPO / "src" / "baseline_v2.py")
b2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b2)

PASS = {"result": "pass", "tests": {}}


def v1_dec(choice, repair=None):
    return {"case_id": "c", "choice": choice, "repair": repair, "evidence": ["check.result = x"], "reason": "r"}


class TestRules(unittest.TestCase):
    def decide(self, v1_out, cm=PASS):
        with mock.patch.object(b2, "check_model", return_value=cm), \
             mock.patch.object(b2.v1, "decide", return_value=v1_out) as d:
            return b2.decide(Path("runs/x/c"), Path("runs/w/c"), {}), d

    def test_model_fail_escalates_without_repair(self):
        cm = {"result": "fail", "tests": {"speed_bound": {"pass": False, "speed_max": 60.0}}}
        dec, d = self.decide(v1_dec("fused"), cm)
        self.assertEqual((dec["choice"], dec["criterion"], dec["repair"]), ("escalate", "model_fails", None))
        self.assertIn("check_model.tests.speed_bound.speed_max = 60.0", dec["evidence"])
        d.assert_not_called()

    def test_model_tool_error_escalates(self):
        dec, _ = self.decide(v1_dec("fused"), {"error": "missing variables"})
        self.assertEqual((dec["choice"], dec["criterion"]), ("escalate", "model_fails"))

    def test_shift_plus_other_repair_escalates(self):
        rep = [{"action": "rescale", "param": 0.01}, {"action": "shift_time", "param": -4.0}]
        dec, _ = self.decide(v1_dec("repair", rep))
        self.assertEqual((dec["choice"], dec["criterion"], dec["repair"]), ("escalate", "shift_plus_repair", rep))

    def test_single_shift_is_kept(self):
        rep = {"action": "shift_time", "param": -3.0}
        dec, _ = self.decide(v1_dec("repair", rep))
        self.assertEqual((dec["choice"], dec["criterion"]), ("repair", None))

    def test_two_repairs_without_shift_are_kept(self):
        rep = [{"action": "rescale", "param": 0.01}, {"action": "flip_sign", "param": "v"}]
        dec, _ = self.decide(v1_dec("repair", rep))
        self.assertEqual(dec["choice"], "repair")

    def test_shift_then_model_only_is_unchanged(self):
        rep = [{"action": "shift_time", "param": -2.0}, {"action": "rescale", "param": 0.01}]
        dec, _ = self.decide(v1_dec("model_only", rep))
        self.assertEqual((dec["choice"], dec["criterion"]), ("model_only", None))

    def test_v1_tool_error_gets_criterion(self):
        dec, _ = self.decide(v1_dec("escalate"))
        self.assertEqual(dec["criterion"], "tool_error")

    def test_fused_and_evidence_order(self):
        dec, _ = self.decide(v1_dec("fused"))
        self.assertEqual((dec["choice"], dec["criterion"]), ("fused", None))
        self.assertEqual(dec["evidence"][0], "check_model.result = pass")
        self.assertEqual(list(dec), ["case_id", "choice", "repair", "criterion", "evidence", "reason"])


class TestEndToEnd(unittest.TestCase):
    """Real tools on 72 h of the clean October fixtures (repairs are written under runs/, so work goes there)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=REPO / "runs", ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.case = self.tmp / "case01"
        self.case.mkdir()
        with xr.open_dataset(REPO / "fixtures/hfr_20211018.nc") as h:
            h.isel(time=slice(120, 192)).load().to_netcdf(self.case / "radar.nc")
        self.thr = b2.v1.ft.load_thresholds()

    def model(self, k):
        with xr.open_dataset(REPO / "fixtures/hycom_20211018.nc") as m:
            m = m.load()
        for c in ("u", "v"):
            m[c] = m[c] * k
            m[c].attrs["units"] = "m/s"
        m.to_netcdf(self.case / "model.nc")

    def test_clean_pair_is_fused(self):
        self.model(1)
        dec = b2.decide(self.case, self.tmp / "work" / "case01", self.thr)
        self.assertEqual((dec["choice"], dec["criterion"]), ("fused", None), dec)

    def test_model_x100_escalates(self):
        self.model(100)
        dec = b2.decide(self.case, self.tmp / "work" / "case01", self.thr)
        self.assertEqual((dec["choice"], dec["criterion"]), ("escalate", "model_fails"), dec)


if __name__ == "__main__":
    unittest.main()
