"""Tests for src/loop_combine.py on made-up loop rows (no forecasts). Run: python -m unittest tests.test_loop_combine"""
import importlib.util
import unittest
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("loop_combine", REPO / "src" / "loop_combine.py")
lc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lc)


def rows(scen, agent_name, p_agent, p_perfect, seeds=(0, 1)):
    out = []
    for s in seeds:
        for pol, p in ((agent_name, p_agent), ("perfect", p_perfect)):
            for k in (1, 2):
                out.append({"scenario": scen, "policy": pol, "period": k, "seed": s, "radar_used": True,
                            "silent_error": pol != "perfect" and k == 2, "false_alarm": False, "escalated": False,
                            "reforecast": False, "reforecast_radar_clean": None,
                            "p_found_cum": p + 0.01 * s if k == 2 else 0.1})
    return pd.DataFrame(out)


class TestCombine(unittest.TestCase):
    def test_renamed_agents_cover_both_sets(self):
        df = lc.combine([rows("L1", "agent_loopv2_rep1", 0.8, 0.7), rows("M1", "agent_loopv3_rep1", 0.6, 0.7)],
                        {"agent_loopv2_rep1": "agent_rep1", "agent_loopv3_rep1": "agent_rep1"})
        s = lc.summarize(df, ["perfect"])
        self.assertEqual(s["scenarios"], ["L1", "M1"])
        d = s["paired"][0]
        self.assertEqual(d["policy"], "agent_rep1")
        self.assertAlmostEqual(d["mean_diff"], 0.0)                 # (+0.1 - 0.1) / 2
        counts = {p["policy"]: p for p in s["policies"]}
        self.assertEqual(counts["agent_rep1"]["silent_errors"], 2)  # one per scenario, seed 0 only

    def test_missing_rename_is_an_error(self):
        df = lc.combine([rows("L1", "agent_loopv2_rep1", 0.8, 0.7), rows("M1", "agent_loopv3_rep1", 0.6, 0.7)], {})
        with self.assertRaises(ValueError):
            lc.summarize(df, ["perfect"])

    def test_same_scenario_twice_is_an_error(self):
        with self.assertRaises(ValueError):
            lc.combine([rows("L1", "a", 0.8, 0.7), rows("L1", "a", 0.8, 0.7)], {})


if __name__ == "__main__":
    unittest.main()
