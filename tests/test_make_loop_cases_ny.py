import importlib.util
import tempfile
import unittest
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("make_loop_cases_ny", REPO / "src" / "make_loop_cases_ny.py")
ny = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ny)


class CheckWindowsTest(unittest.TestCase):
    def test_flags_delivery_on_failed_window(self):
        ends = pd.date_range("2026-10-01 06:00", periods=8, freq="6h")
        res = pd.DataFrame({"window_end": ends.astype(str), "result": ["pass"] * 7 + ["fail"]})
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.csv"
            res.to_csv(p, index=False)
            scen = [("A", "2026-10-01 00:00", (), None), ("B", "2026-10-02 00:00", (), None)]
            self.assertEqual(ny.check_windows(scen, p), [("B", 4)])

    def test_real_scenarios_are_unique_and_ordered(self):
        ids = [s[0] for s in ny.SCENARIOS]
        self.assertEqual(ids, [f"N{i}" for i in range(1, 9)])
        self.assertEqual(ny.SEED, 1211)


if __name__ == "__main__":
    unittest.main()
