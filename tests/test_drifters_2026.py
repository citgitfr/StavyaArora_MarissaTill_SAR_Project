import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import drifters_2026 as d26  # noqa: E402


def raw(times, lats, lons):
    return pd.DataFrame({"time": pd.to_datetime(times, utc=True), "latitude": lats, "longitude": lons})


class CleanTest(unittest.TestCase):
    def test_hourly_interpolation_and_spike(self):
        t = ["2026-10-01 00:00", "2026-10-01 00:30", "2026-10-01 01:30", "2026-10-01 02:00", "2026-10-01 03:00"]
        lat = [32.0, 32.001, 33.0, 32.004, 32.006]           # 01:30 is a 100 km spike
        h, n = d26.clean(raw(t, lat, [-118.0] * 5))
        self.assertEqual(n["spikes_dropped"], 1)
        self.assertEqual(list(h["time"].dt.hour), [0, 1, 2, 3])
        self.assertTrue(np.all(h["lat"] < 32.01))

    def test_long_gap_left_missing(self):
        t = ["2026-10-01 00:00", "2026-10-01 01:00", "2026-10-01 07:00", "2026-10-01 08:00"]
        h, n = d26.clean(raw(t, [32.0, 32.001, 32.006, 32.007], [-118.0] * 4), max_gap=3)
        self.assertEqual(list(h["time"].dt.hour), [0, 1, 7, 8])
        self.assertEqual(n["hours_missing"], 5)

    def test_duplicates_averaged(self):
        t = ["2026-10-01 00:00", "2026-10-01 00:00", "2026-10-01 01:00"]
        h, n = d26.clean(raw(t, [32.0, 32.002, 32.003], [-118.0] * 3))
        self.assertAlmostEqual(h["lat"].iloc[0], 32.001)
        self.assertEqual(n["positions"], 2)


if __name__ == "__main__":
    unittest.main()
