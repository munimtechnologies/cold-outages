# SPDX-License-Identifier: Apache-2.0
"""Offline tests for truth3_core (standard library only). MV2 of Munim, Inc. Made with AI
agents working in MV2's name. Apache-2.0."""
import datetime as dt
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth3_core as t3  # noqa: E402

UTC = dt.timezone.utc


def ep(*a):
    return int(dt.datetime(*a, tzinfo=UTC).timestamp())


class TestTime(unittest.TestCase):
    def test_winter_and_summer(self):
        self.assertEqual(t3.central_to_utc(dt.datetime(2025, 1, 18, 2, 0)), dt.datetime(2025, 1, 18, 8, 0, tzinfo=UTC))
        self.assertEqual(t3.central_to_utc(dt.datetime(2025, 7, 1, 12, 0)), dt.datetime(2025, 7, 1, 17, 0, tzinfo=UTC))

    def test_fall_back(self):
        self.assertEqual(t3.central_to_utc(dt.datetime(2025, 11, 2, 1, 30), False),
                         dt.datetime(2025, 11, 2, 6, 30, tzinfo=UTC))
        self.assertEqual(t3.central_to_utc(dt.datetime(2025, 11, 2, 1, 30), True),
                         dt.datetime(2025, 11, 2, 7, 30, tzinfo=UTC))
        self.assertEqual(t3.central_to_utc(dt.datetime(2025, 11, 2, 2, 0)), dt.datetime(2025, 11, 2, 8, 0, tzinfo=UTC))

    def test_spring_forward(self):
        self.assertEqual(t3.central_to_utc(dt.datetime(2025, 3, 9, 1, 59)), dt.datetime(2025, 3, 9, 7, 59, tzinfo=UTC))
        self.assertEqual(t3.central_to_utc(dt.datetime(2025, 3, 9, 3, 0)), dt.datetime(2025, 3, 9, 8, 0, tzinfo=UTC))
        self.assertEqual(t3._nth_sunday(2026, 3, 2), dt.date(2026, 3, 8))
        self.assertEqual(t3._nth_sunday(2026, 11, 1), dt.date(2026, 11, 1))

    def test_days(self):
        days = t3.wanted_op_days(t3.d(2025, 1, 3), t3.d(2025, 1, 25))
        self.assertEqual(days[0], dt.date(2025, 1, 2))
        self.assertEqual(days[-1], dt.date(2025, 1, 25))
        self.assertEqual(len(days), 24)
        self.assertEqual(t3.guess_op_day("2026-12-26T05:25:37-06:00"), dt.date(2026, 10, 27))

    def test_windows_are_minus_28(self):
        for ev, ct in (("E2025", "C2025"), ("E2026", "C2026")):
            self.assertEqual(t3.WINDOWS[ev][0] - t3.WINDOWS[ct][0], dt.timedelta(days=28))
            self.assertEqual(t3.WINDOWS[ev][1] - t3.WINDOWS[ct][1], dt.timedelta(days=28))


class TestClasses(unittest.TestCase):
    def test_fossil(self):
        for t, want in (("CCGT90", True), ("DSL", True), ("SCLE90", True), ("CLLIG", True),
                        ("WIND", False), ("PVGR", False), ("NUC", False), ("RENEW", False),
                        ("HYDRO", False), ("", False)):
            self.assertEqual(t3.is_fossil(t), want, t)

    def test_status_bits(self):
        self.assertEqual(t3.status_bit("OUT"), t3.BIT_FAIL)
        self.assertEqual(t3.status_bit("EMRSWGR"), t3.BIT_FAIL)
        self.assertEqual(t3.status_bit("OFFQS"), t3.BIT_OFF)
        self.assertEqual(t3.status_bit("OFF"), t3.BIT_OFF)
        for s in ("ON", "EMR", "SHUTDOWN", "ONTEST", ""):
            self.assertEqual(t3.status_bit(s), t3.BIT_ON, s)
        self.assertEqual(t3.station("ALPHA_CT1"), "ALPHA")


CSV = ("SCED Time Stamp,Repeated Hour Flag,QSE,Resource Name,Resource Type,HSL,"
       "Telemetered Resource Status,Base Point,Telemetered Net Output \n"
       "01/18/2025 02:00:15,N,Q1,ALPHA_CT1,SCGT90,150,OUT,0,0.5\n"
       "01/18/2025 02:00:15,N,Q1,BETA_W1,WIND,0,ON,0,\n"
       "short,row\n")


class TestParse(unittest.TestCase):
    def test_rows(self):
        rows = list(t3.iter_gen_rows(io.StringIO(CSV)))
        self.assertEqual(len(rows), 2)
        e, res, typ, st, hsl, out, day = rows[0]
        self.assertEqual(e, ep(2025, 1, 18, 8, 0, 15))
        self.assertEqual((res, typ, st, hsl, out, day), ("ALPHA_CT1", "SCGT90", "OUT", 150.0, 0.5, "01/18/2025"))
        self.assertIsNone(rows[1][5])

    def test_missing_column(self):
        with self.assertRaises(ValueError):
            list(t3.iter_gen_rows(io.StringIO("SCED Time Stamp,HSL\n01/01/2025 00:00:00,1\n")))


def row(e, res, typ, st, hsl=0.0, out=0.0):
    return (e, res, typ, st, hsl, out, "")


class TestAgg(unittest.TestCase):
    def test_k_means(self):
        H = t3.ehour(t3.d(2025, 10, 1))
        agg = t3.SCEDAgg(k_range=(H, H + 3))
        agg.feed([row(H * 3600 + 10, "A_CT1", "CCGT90", "ON", 300, 100.0),
                  row(H * 3600 + 310, "A_CT1", "CCGT90", "ON", 300, 200.0),
                  row(H * 3600 + 10, "W_1", "WIND", "ON", 100, 50.0)])
        self.assertEqual(agg.hourly_mean_output("A_CT1", [H, H + 1]), [150.0, None])
        self.assertNotIn("W_1", agg.k_sum)

    def test_masks_and_labels(self):
        L = t3.ehour(t3.d(2025, 1, 18))
        agg = t3.SCEDAgg(label_ranges=[(L, L + 5)])
        ts = (L + 1) * 3600 + 5
        agg.feed([row(L * 3600 + 5, "A_CT1", "CCGT90", "ON", 300),
                  row(ts, "A_CT1", "CCGT90", "OUT", 300),
                  row(ts, "G_1", "GSREH", "OUT", 100),
                  row(ts, "W_1", "WIND", "OUT", 0),
                  row((L + 2) * 3600 + 5, "A_CT1", "CCGT90", "OFF", 300)])
        m = agg.mask["A_CT1"]
        self.assertEqual(m, {L: t3.BIT_ON, L + 1: t3.BIT_FAIL, L + 2: t3.BIT_OFF})
        self.assertNotIn("W_1", agg.mask)
        self.assertEqual(agg.fossil_out_mean(L + 1), 400.0)
        self.assertIsNone(agg.fossil_out_mean(L + 10))
        self.assertEqual(t3.label(m, L + 2), "FAIL")
        self.assertEqual(t3.label(m, L + 3), "SHUT")
        self.assertEqual(t3.label(m, L + 5), "OTHER")

    def test_transitions(self):
        T = t3.ehour(t3.d(2026, 1, 22))
        agg = t3.SCEDAgg(table_range=(T, T + 48))
        rows = [row((T + 5) * 3600, "W_1", "WIND", "ON", 50),
                row((T + 1) * 3600, "W_1", "WIND", "OUT", 0),
                row((T - 2) * 3600, "W_1", "WIND", "ON", 80),
                row(T * 3600, "W_1", "WIND", "ON", 90),
                row((T - 1) * 3600, "B_1", "CCGT90", "OUT", 0),
                row(T * 3600, "B_1", "CCGT90", "OUT", 0)]
        agg.feed(rows)
        self.assertEqual(len(agg.transitions), 1)
        tr = agg.transitions[0]
        self.assertEqual(tr["resource"], "W_1")
        self.assertEqual(tr["from_status"], "ON")
        self.assertEqual(tr["to_status"], "OUT")
        self.assertEqual(tr["hsl_before_mw"], 90)
        self.assertEqual(tr["out_utc"], dt.datetime.fromtimestamp((T + 1) * 3600, tz=UTC).isoformat())
        self.assertEqual(tr["back_utc"], dt.datetime.fromtimestamp((T + 5) * 3600, tz=UTC).isoformat())
        self.assertEqual(tr["back_status"], "ON")
        self.assertEqual(agg.type_out_mean("WIND", T + 1), 90.0)
        self.assertEqual(agg.type_out_mean("CCGT90", T), 0.0)


class TestCrosswalk(unittest.TestCase):
    def test_pearson(self):
        r, n = t3.pearson([1, 2, 3, None], [2, 4, 6, 8], min_n=3)
        self.assertAlmostEqual(r, 1.0)
        self.assertEqual(n, 3)
        self.assertEqual(t3.pearson([1, 2, 3, None], [2, 4, 6, 8]), (None, 3))
        self.assertIsNone(t3.pearson([1.0] * 30, list(range(30)))[0])

    def test_match(self):
        xs = [float(i % 10) for i in range(250)]
        sced = {"ALPHA_CC1": [2 * x for x in xs], "ALPHA_CC2": [x + 1 for x in xs],
                "BETA_U1": [float((i * 7) % 10) for i in range(250)]}
        m = t3.match_unit(xs, sced)
        self.assertTrue(m["matched"])
        self.assertIn(m["resource"], ("ALPHA_CC1", "ALPHA_CC2"))
        self.assertGreater(m["r"], 0.999)
        self.assertEqual(m["second_resource"], "BETA_U1")
        self.assertAlmostEqual(m["r_other_station"], 2.25 / 8.25, places=6)
        self.assertEqual(m["pos_hours"], 225)

    def test_no_margin(self):
        xs = [float(i % 10) for i in range(250)]
        m = t3.match_unit(xs, {"ALPHA_CC1": list(xs), "GAMMA_U1": [3 * x for x in xs]})
        self.assertFalse(m["matched"])
        self.assertTrue(m["reason"].startswith("margin"))

    def test_low_r_and_few_hours(self):
        xs = [float(i % 10) for i in range(250)]
        m = t3.match_unit(xs, {"BETA_U1": [float((i * 7) % 10) for i in range(250)]})
        self.assertFalse(m["matched"])
        self.assertTrue(m["reason"].startswith("best r below"))
        m = t3.match_unit([0.0] * 240 + [5.0] * 10, {"A_1": list(range(250))})
        self.assertFalse(m["matched"])
        self.assertTrue(m["reason"].startswith("fewer"))


class TestScore(unittest.TestCase):
    def test_f_share(self):
        self.assertEqual(t3.f_share(["FAIL", "SHUT", "SHUT", "OTHER"]), (1 / 3, 1, 2))
        self.assertEqual(t3.f_share([]), (None, 0, 0))

    def test_peak_days(self):
        base = t3.ehour(t3.d(2026, 1, 22))
        hourly = {base: 10.0, base + 24: 20.0, base + 48: 5.0, base + 72: 30.0, base + 73: None}
        self.assertEqual(t3.peak_days(hourly),
                         [dt.date(2026, 1, 25), dt.date(2026, 1, 23), dt.date(2026, 1, 22)])

    def test_score_and_brier(self):
        ev = ["FAIL"] * 20 + ["SHUT"] * 12
        ct = ["FAIL"] * 10 + ["SHUT"] * 25
        s = t3.score(0.5, ev, ct, ["FAIL"] * 5, {"E2025": 0.7, "E2026": 0.5})
        self.assertFalse(s["X1"]["held"])
        self.assertTrue(s["X2"]["held"])
        self.assertTrue(s["X3"]["held"])
        self.assertTrue(s["X4"]["held"])
        self.assertIsNone(s["X5"]["held"])
        self.assertFalse(s["X6"]["held"])
        b, n = t3.brier(s)
        self.assertEqual(n, 5)
        self.assertAlmostEqual(b, 1.415 / 5)


if __name__ == "__main__":
    unittest.main()
