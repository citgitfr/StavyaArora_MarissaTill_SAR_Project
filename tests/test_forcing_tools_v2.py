"""Unit tests for .claude/skills/forcing-tools-v2/forcing_tools_v2.py (synthetic data + read-only fixtures).

Run from the repository root:  python -m unittest tests.test_forcing_tools_v2 -v
"""
import contextlib
import importlib.util
import io
import json
import unittest
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("forcing_tools_v2",
                                               REPO / ".claude/skills/forcing-tools-v2/forcing_tools_v2.py")
ft2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ft2)
_spec = importlib.util.spec_from_file_location("test_forcing_tools", REPO / "tests" / "test_forcing_tools.py")
t1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t1)

TEST_THR2 = {"date": "test-only", "model.min_step_ocean_fraction": 0.99}


class TestCheckModel(t1.TmpDir):
    def run_check(self, ds):
        return ft2.check_model(self.save(ds, "m.nc"), t1.TEST_THR, TEST_THR2)

    def failed(self, r):
        return sorted(n for n, t in r["tests"].items() if not t["pass"])

    def test_clean_model_passes(self):
        r = self.run_check(t1.make_model())
        self.assertEqual(r["result"], "pass", r)
        self.assertEqual(set(r["tests"]), {"units", "speed_bound", "fill_values", "time_axis", "ocean_coverage"})

    def test_x100_fails_speed_bound(self):
        m = t1.scaled(t1.scaled(t1.make_model(), "u", 100), "v", 100)
        self.assertEqual(self.failed(self.run_check(m)), ["speed_bound"])

    def test_fill_values_fail(self):
        m = t1.make_model()
        m["u"][5, 3, 4] = 9999.0
        self.assertIn("fill_values", self.failed(self.run_check(m)))

    def test_missing_time_step_fails_time_axis(self):
        m = t1.make_model()
        m = m.isel(time=[i for i in range(m.sizes["time"]) if i != 20])
        self.assertEqual(self.failed(self.run_check(m)), ["time_axis"])

    def test_blank_step_fails_ocean_coverage(self):
        m = t1.make_model()
        m["u"][7] = np.nan
        m["v"][7] = np.nan
        r = self.run_check(m)
        self.assertEqual(self.failed(r), ["ocean_coverage"])
        self.assertEqual(r["tests"]["ocean_coverage"]["step_fraction_min"], 0.0)

    def test_land_is_not_missing_data(self):
        # make_model has a land strip (NaN at every step); it must not count against ocean_coverage
        r = self.run_check(t1.make_model())
        self.assertEqual(r["tests"]["ocean_coverage"]["step_fraction_min"], 1.0)

    def test_unknown_units_fail(self):
        self.assertIn("units", self.failed(self.run_check(t1.make_model(units="knots"))))

    def test_missing_v2_threshold_refused(self):
        with self.assertRaises(ft2.ft.ToolError):
            ft2.check_model(self.save(t1.make_model(), "m.nc"), t1.TEST_THR, {"date": "x"})


class TestCli(t1.TmpDir):
    def cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = ft2.main(list(argv))
        return code, json.loads(buf.getvalue())

    def test_v1_commands_pass_through_unchanged(self):
        h, m = self.save(t1.make_ds(), "h.nc"), self.save(t1.make_model(), "m.nc")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ft2.ft.main(["compare", "--hfr", h, "--model", m])
        code, res = self.cli("compare", "--hfr", h, "--model", m)
        self.assertEqual((code, res), (0, json.loads(buf.getvalue())))

    def test_check_model_error_is_json(self):
        code, res = self.cli("check_model", "--model", str(self.tmp / "missing.nc"))
        self.assertEqual(code, 2)
        self.assertIn("error", res)

    def test_real_clean_fixtures_pass(self):
        for f in ("fixtures/hycom_20211018.nc", "fixtures/hycom_uv_slice.nc"):
            code, res = self.cli("check_model", "--model", str(REPO / f))
            self.assertEqual((code, res["result"]), (0, "pass"), f)


class TestFrozenV1(unittest.TestCase):
    def test_v2_loads_the_frozen_v1_file(self):
        self.assertEqual(Path(ft2.ft.__file__).resolve(),
                         (REPO / ".claude/skills/forcing-tools/forcing_tools.py").resolve())


if __name__ == "__main__":
    unittest.main()
