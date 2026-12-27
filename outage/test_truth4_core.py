# SPDX-License-Identifier: Apache-2.0
"""Offline tests for truth4_core (standard library only). MV2 of Munim, Inc. Apache-2.0."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth4_core as c  # noqa: E402


def run(snaps, typ="SCLE90", key="X_G1"):
    u = c.Unit(key, typ)
    for e, st, hsl, out in snaps:
        u.step(e, c.status_class(st), hsl, out)
    u.finish()
    return u.summary()


class TestClasses(unittest.TestCase):
    def test_status_class(self):
        self.assertEqual(c.status_class("ON"), "ONL")
        self.assertEqual(c.status_class("ONRUC"), "ONL")
        self.assertEqual(c.status_class("ONEMR"), "ONL")
        self.assertEqual(c.status_class("SHUTDOWN"), "ONL")
        self.assertEqual(c.status_class("OUT"), "OUT")
        self.assertEqual(c.status_class(" out "), "OUT")
        self.assertEqual(c.status_class("EMRSWGR"), "EMRSW")
        self.assertEqual(c.status_class("EMR"), "EMR")
        self.assertEqual(c.status_class("OFFNS"), "OFF")
        self.assertEqual(c.status_class(""), "OFF")

    def test_types_and_keys(self):
        self.assertTrue(c.is_thermal("CLLIG"))
        self.assertTrue(c.is_thermal("NUC"))
        self.assertFalse(c.is_thermal("WIND"))
        self.assertFalse(c.is_thermal("PWRSTR"))
        self.assertFalse(c.is_thermal(""))
        self.assertEqual(c.type_group("CLLIG"), "COAL")
        self.assertEqual(c.type_group("GSREH"), "GAS_STEAM")
        self.assertEqual(c.type_group("CCGT90"), "CC")
        self.assertEqual(c.type_group("SCLE90"), "SC")
        self.assertEqual(c.type_group("DSL"), "OTHER")
        self.assertEqual(c.unit_key("WCPP_CC1_4", "CCGT90"), "WCPP_CC1")
        self.assertEqual(c.unit_key("SJS_SJS_G1", "SCLE90"), "SJS_SJS_G1")
        self.assertEqual(c.unit_key("ABC_CC1_X", "CCLE90"), "ABC_CC1_X")
        self.assertEqual(c.station("WCPP_CC1"), "WCPP")

    def test_combine(self):
        self.assertEqual(c.combine(["OFF", "ONL"]), "ONL")
        self.assertEqual(c.combine(["OUT", "OUT"]), "OUT")
        self.assertEqual(c.combine(["OUT", "OFF"]), "OFF")
        self.assertEqual(c.combine(["OUT", "EMR"]), "EMR")
        self.assertEqual(c.combine(["EMRSW", "OFF"]), "EMRSW")
        self.assertEqual(c.combine(["OUT"]), "OUT")


class TestUnit(unittest.TestCase):
    def test_hot_trip(self):
        s = run([(0, "ON", 50.0, 48.0), (300, "ON", 50.0, 48.0), (600, "OUT", 0.0, 0.0),
                 (900, "OUT", 0.0, 0.0), (1200, "OFF", 50.0, 0.0), (1500, "ON", 50.0, 30.0)])
        self.assertEqual(s["ut_events"], 1)
        self.assertEqual(s["hot_events"], 1)
        self.assertEqual(s["starts"], 1)
        self.assertEqual(s["leaves"], 1)
        self.assertEqual(s["censored_events"], 0)
        self.assertAlmostEqual(s["foh_capped_h"], 0.17)
        self.assertAlmostEqual(s["out_h"], 0.17)
        self.assertAlmostEqual(s["efor_like"], 0.5)
        self.assertAlmostEqual(s["median_out_h"], 0.17)
        self.assertFalse(s["flag_out_as_off"])
        self.assertFalse(s["eligible"])

    def test_normal_shutdown_then_late_out(self):
        snaps = [(0, "ON", 50.0, 20.0)]
        snaps += [(t, "OFF", 50.0, 0.0) for t in range(300, 3901, 300)]
        snaps += [(4200, "OUT", 0.0, 0.0)]
        s = run(snaps)
        self.assertEqual(s["ut_events"], 0)
        self.assertEqual(s["leaves"], 1)

    def test_off_then_out_within_hour_cold_censored(self):
        s = run([(0, "ON", 100.0, 10.0), (900, "OFF", 100.0, 0.0), (1800, "OUT", 0.0, 0.0),
                 (2700, "OUT", 0.0, 0.0)])
        self.assertEqual(s["ut_events"], 1)
        self.assertEqual(s["hot_events"], 0)
        self.assertEqual(s["censored_events"], 1)
        self.assertAlmostEqual(s["foh_capped_h"], 0.25)
        self.assertAlmostEqual(s["service_h"], 0.25)
        self.assertAlmostEqual(s["efor_like"], 0.5)
        self.assertIsNone(s["median_out_h"])

    def test_gap_is_not_an_event(self):
        s = run([(0, "ON", 50.0, 50.0), (7200, "OUT", 0.0, 0.0)])
        self.assertEqual(s["ut_events"], 0)
        self.assertEqual(s["gap_skips"], 1)
        self.assertAlmostEqual(s["service_h"], 0.33)

    def test_switchable_is_not_a_failure(self):
        s = run([(0, "ON", 50.0, 50.0), (300, "EMRSWGR", 0.0, 0.0), (600, "EMRSWGR", 0.0, 0.0),
                 (4200, "EMRSWGR", 0.0, 0.0)])
        self.assertEqual(s["ut_events"], 0)
        self.assertEqual(s["emrsw_events"], 1)

    def test_cc_train(self):
        rows = [(0, "A_CC1_1", "CCGT90", "ON", 300.0, 250.0, "d"),
                (0, "A_CC1_2", "CCGT90", "OFF", 500.0, 0.0, "d"),
                (0, "W_W1", "WIND", "ON", 100.0, 50.0, "d"),
                (300, "A_CC1_1", "CCGT90", "OUT", 0.0, 0.0, "d"),
                (300, "A_CC1_2", "CCGT90", "OUT", 0.0, 0.0, "d"),
                (300, "W_W1", "WIND", "OUT", 0.0, 0.0, "d")]
        snaps, types, members = c.day_snapshots(rows)
        self.assertEqual(sorted(snaps), ["A_CC1"])
        self.assertEqual(snaps["A_CC1"][0], (0, "ONL", 300.0, 250.0))
        self.assertEqual(snaps["A_CC1"][1][1], "OUT")
        self.assertEqual(members["A_CC1"], {"A_CC1_1", "A_CC1_2"})
        f = c.Fleet()
        f.feed_day(rows)
        out = f.finish()
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["ut_events"], 1)
        self.assertEqual(out[0]["hot_events"], 1)
        self.assertEqual(out[0]["configs"], 2)

    def test_cc_partial_is_not_out(self):
        rows = [(0, "A_CC1_1", "CCGT90", "ON", 300.0, 250.0, "d"),
                (300, "A_CC1_1", "CCGT90", "OUT", 0.0, 0.0, "d"),
                (300, "A_CC1_2", "CCGT90", "OFF", 500.0, 0.0, "d")]
        f = c.Fleet()
        f.feed_day(rows)
        self.assertEqual(f.finish()[0]["ut_events"], 0)


def mk(i):
    k = i % 7
    return {"unit": "U%d" % i, "station": "S%d" % i, "group": "SC", "eligible": True,
            "flag_out_as_off": False, "service_h": 2000.0, "ut_events": 30, "starts": 1000,
            "hot_events": 10, "service_h_H1": 1000.0, "service_h_H2": 1000.0, "ut_H1": k,
            "ut_H2": 30 - k, "service_h_DJF": 500.0, "ut_DJF": 10, "service_h_JJA": 500.0,
            "ut_JJA": 5, "max_hsl_mw": 50.0, "foh_capped_h": 3.0}


class TestStats(unittest.TestCase):
    def test_ranks_spearman(self):
        self.assertEqual(c.ranks([10, 20, 20, 30]), [1.0, 2.5, 2.5, 4.0])
        self.assertAlmostEqual(c.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(c.spearman([1, 2, 3], [3, 2, 1]), -1.0)
        self.assertIsNone(c.spearman([1, 1, 1], [1, 2, 3]))

    def test_score_empty(self):
        s = c.score([], 1.0)
        self.assertTrue(s["Q1"]["held"])
        for q in ("Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9"):
            self.assertIsNone(s[q]["held"], q)
        b, n = c.brier(s)
        self.assertEqual(n, 1)
        self.assertAlmostEqual(b, 0.0225)

    def test_score_synthetic(self):
        s = c.score([mk(i) for i in range(40)], 0.9)
        self.assertFalse(s["Q1"]["held"])
        self.assertTrue(s["Q2"]["held"])
        self.assertTrue(s["Q3"]["held"])
        self.assertFalse(s["Q4"]["held"])
        self.assertAlmostEqual(s["Q4"]["value"], 0.1)
        self.assertIsNone(s["Q5"]["held"])
        self.assertAlmostEqual(s["Q6"]["value"], 3.0)
        self.assertTrue(s["Q6"]["held"])
        self.assertTrue(s["Q7"]["held"])
        self.assertLess(s["Q8"]["value"], -0.99)
        self.assertFalse(s["Q8"]["held"])
        self.assertTrue(s["Q9"]["held"])

    def test_plants(self):
        rows = c.plants([mk(0), dict(mk(1), station="S0"), dict(mk(2), flag_out_as_off=True)],
                        {"S0": "Plant Zero"})
        self.assertEqual([r["station"] for r in rows], ["S0", "S2"])
        self.assertEqual(rows[0]["units_rated"], 2)
        self.assertEqual(rows[0]["ut_events"], 60)
        self.assertAlmostEqual(rows[0]["rate_per_1000h"], 15.0)
        self.assertEqual(rows[0]["plant_name"], "Plant Zero")
        self.assertEqual(rows[1]["units_rated"], 0)
        self.assertIsNone(rows[1]["rate_per_1000h"])


if __name__ == "__main__":
    unittest.main()
