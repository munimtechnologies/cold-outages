# SPDX-License-Identifier: Apache-2.0
"""Offline tests for truth3_namecheck (standard library only). MV2 of Munim, Inc. Made with AI
agents working in MV2's name. Apache-2.0."""
import csv
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import truth3_namecheck as nc  # noqa: E402

TRIPS = [
    {"window": "E2025", "plant_id_eia": "1", "unit": "A", "label": "FAIL", "trip_start_utc": "2025-01-20T12:00:00+00:00"},
    {"window": "E2025", "plant_id_eia": "2", "unit": "B", "label": "SHUT", "trip_start_utc": "2025-01-21T12:00:00+00:00"},
    {"window": "C2025", "plant_id_eia": "1", "unit": "A", "label": "SHUT", "trip_start_utc": "2024-12-20T00:00:00+00:00"},
    {"window": "E2026", "plant_id_eia": "3", "unit": "C", "label": "UNMATCHED", "trip_start_utc": "2026-01-25T00:00:00+00:00"},
]
CROSS = [
    {"plant_id_eia": "1", "unit": "A", "cap_k_mw": "100.0", "matched": "True"},
    {"plant_id_eia": "2", "unit": "B", "cap_k_mw": "50.0", "matched": "True"},
    {"plant_id_eia": "3", "unit": "C", "cap_k_mw": "50.0", "matched": "False"},
]


def write(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow(r)


class TestNameCheck(unittest.TestCase):
    def test_sensitivity(self):
        out = nc.sensitivity(TRIPS, CROSS, {("2", "B")}, {"E2025": {"2025-01-20"}}, {"E2025": 0.7, "E2026": None})
        self.assertEqual(out["dropped_units"], ["2/B"])
        self.assertEqual(out["dropped_trips"], 1)
        self.assertAlmostEqual(out["x1_share_name_checked"], 0.5)
        self.assertEqual(out["windows"]["E2025"]["all"], [0.5, 1, 1])
        self.assertEqual(out["windows"]["E2025"]["name_checked"], [1.0, 1, 0])
        self.assertEqual(out["windows"]["C2025"]["all"], [0.0, 0, 1])
        self.assertEqual(out["windows"]["E2026"]["all"], [None, 0, 0])
        p = out["predictions_name_checked"]
        self.assertFalse(p["X1"]["held"])
        self.assertEqual(p["X2"]["n"], 1)
        self.assertIsNone(p["X2"]["held"])
        self.assertIsNone(p["X5"]["held"])
        self.assertIsNone(p["X6"]["held"])

    def test_shipped_units(self):
        units = nc.read_units(os.path.join(HERE, "truth3_namecheck_units.csv"))
        self.assertEqual(len(units), 7)
        self.assertIn(("3631", "CT8"), units)
        self.assertIn(("55470", "EPN802"), units)

    def test_main(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "truth3_trips.csv"), TRIPS)
            write(os.path.join(d, "crosswalk.csv"), CROSS)
            write(os.path.join(d, "units.csv"), [{"plant_id_eia": "2", "unit": "B"}])
            with open(os.path.join(d, "truth3.json"), "w", encoding="utf-8") as f:
                json.dump({"peak_days": {"E2025": ["2025-01-20"]}, "x6_r": {"E2025": 0.7, "E2026": 0.8}}, f)
            argv = ["x", "--out-dir", d, "--units", os.path.join(d, "units.csv")]
            with mock.patch.object(sys, "argv", argv), mock.patch("builtins.print"):
                nc.main()
            with open(os.path.join(d, "truth3_namecheck.json"), encoding="utf-8") as f:
                got = json.load(f)
            self.assertEqual(got["dropped_trips"], 1)
            self.assertTrue(got["predictions_name_checked"]["X6"]["held"])


if __name__ == "__main__":
    unittest.main()
