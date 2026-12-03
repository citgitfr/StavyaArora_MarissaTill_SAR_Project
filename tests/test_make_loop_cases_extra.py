import importlib.util
import unittest
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("make_loop_cases_extra", REPO / "src" / "make_loop_cases_extra.py")
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)


class ExtraScenariosTest(unittest.TestCase):
    def test_ids_faults_and_seeds(self):
        self.assertEqual([s[0] for s in ex.scenarios("delmarva")], [f"D{i}" for i in range(1, 9)])
        self.assertEqual([s[0] for s in ex.scenarios("mendo_sep")], ["S1", "S2", "S3", "S4"])
        self.assertEqual(ex.fault_names("mendo_sep")["S1"], "x1.25 from period 2")
        self.assertEqual(ex.fault_names("delmarva")["D8"], "clean")
        self.assertEqual(len({r[1] for r in ex.REGIONS.values()}), 3)

    def test_deliveries_inside_window(self):
        for region, (_, _, first, last, starts) in ex.REGIONS.items():
            for t0 in starts:
                for k in range(1, 5):
                    t = pd.Timestamp(t0) + pd.Timedelta(hours=6 * k)
                    self.assertTrue(pd.Timestamp(first) <= t <= pd.Timestamp(last), (region, t0, k))

    def test_scenarios_do_not_overlap(self):
        for _, (_, _, _, _, starts) in ex.REGIONS.items():
            ts = pd.to_datetime(starts)
            self.assertTrue(((ts[1:] - ts[:-1]) >= pd.Timedelta(hours=24)).all())


if __name__ == "__main__":
    unittest.main()
