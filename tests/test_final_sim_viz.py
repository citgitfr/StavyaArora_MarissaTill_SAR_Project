"""Tests for src/final_sim_viz.py on made-up rows (no forecasts). Run: python -m unittest tests.test_final_sim_viz"""
import importlib.util
import unittest
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("final_sim_viz", REPO / "src" / "final_sim_viz.py")
fs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fs)


def rows():
    out = []
    for seed, bump in ((0, 0.0), (1, 0.1)):
        for sid, base in (("L1", 0.5), ("M1", 0.7)):
            for fo, pl, se_ in (("no_qc", "iamsar", True), ("agent", "greedy", False), ("no_qc", "greedy", True)):
                for k in (1, 2):
                    out.append({"scenario": sid, "forcing": fo, "planner": pl, "seed": seed, "period": k,
                                "p_found_cum": base * k / 2 + bump, "silent_error": se_ and k == 2,
                                "escalated": fo == "agent" and k == 2, "reforecast": False})
    return pd.DataFrame(out)


class TestFinalSimViz(unittest.TestCase):
    def test_summary_uses_last_period_and_seeds(self):
        grid, errors, by_scen = fs.summarize(rows())
        g = grid.set_index(["forcing", "planner"])
        self.assertAlmostEqual(g.loc[("agent", "greedy"), "mean_p_found_24h"], 0.65)   # (0.6 + 0.7) / 2 seeds
        self.assertAlmostEqual(g.loc[("agent", "greedy"), "se_over_seeds"], 0.05)
        e = errors.set_index("forcing")
        self.assertEqual(e.loc["no_qc", "silent_errors"], 2)       # seed 0, greedy only: one per scenario
        self.assertEqual(e.loc["agent", "escalations"], 2)
        self.assertEqual(len(by_scen), 6)

    def test_choice_text_flags_silent_errors_and_reforecasts(self):
        f = {"choice": "fused", "silent_error": True, "reforecast": False}
        self.assertIn("FAULTY", fs.choice_text(f))
        f = {"choice": "escalate", "silent_error": False, "reforecast": True}
        self.assertEqual(fs.choice_text(f), "escalated, model used (+ re-forecast)")

    def test_tiers_are_three_forcing_planner_pairs(self):
        self.assertEqual([(f, p) for f, p, _ in fs.TIERS.values()],
                         [("no_qc", "iamsar"), ("rules", "greedy"), ("agent", "greedy")])


if __name__ == "__main__":
    unittest.main()
