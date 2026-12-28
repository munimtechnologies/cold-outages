# Offline tests for truth4x_core (Apache-2.0). Written by AI agents working in MV2's name.
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth4x_core as c  # noqa: E402

HEADER = "unit,station,group,eligible,flag_out_as_off,service_h_H1,service_h_H2,ut_H1,ut_H2\n"


def unit(name, station, group, u1, u2, sh1=2000.0, sh2=2000.0, eligible=True, flag=False):
    return {"unit": name, "station": station, "group": group, "eligible": eligible, "flag": flag,
            "sh1": sh1, "sh2": sh2, "u1": u1, "u2": u2}


class TestRanks(unittest.TestCase):
    def test_ties(self):
        self.assertEqual(c.ranks([3, 1, 3]), [2.5, 1.0, 2.5])

    def test_spearman_monotone(self):
        self.assertAlmostEqual(c.spearman([1, 2, 3, 4], [10, 40, 90, 160]), 1.0)
        self.assertAlmostEqual(c.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)

    def test_pearson_degenerate(self):
        self.assertIsNone(c.pearson([1, 1, 1], [1, 2, 3]))
        self.assertIsNone(c.pearson([1, 2], [1, 2]))


class TestLoad(unittest.TestCase):
    def test_load_and_filter(self):
        text = HEADER + ("A_1,A,SC,True,False,1500.5,1200.0,3,4\n"
                         "A_2,A,SC,True,True,1500.0,1500.0,9,9\n"
                         "B_1,B,CC,False,False,900.0,100.0,0,0\n"
                         "B_2,B,CC,True,False,999.99,5000.0,1,2\n")
        us = c.load_units(text)
        self.assertEqual(len(us), 4)
        self.assertEqual(us[0]["sh1"], 1500.5)
        self.assertEqual(us[0]["u2"], 4)
        self.assertTrue(us[1]["flag"])
        self.assertFalse(us[2]["eligible"])
        self.assertEqual([u["unit"] for u in c.q8_set(us)], ["A_1"])


class TestWithin(unittest.TestCase):
    def test_between_strata_differences_do_not_count(self):
        # Within each stratum H1 and H2 agree; across strata the levels are reversed.
        r1 = [1.0, 2.0, 10.0, 20.0]
        r2 = [1.0, 2.0, 0.1, 0.2]
        res = c.within_corr(r1, r2, ["a", "a", "b", "b"])
        self.assertAlmostEqual(res["value"], 1.0)
        self.assertEqual(res["n"], 4)
        self.assertEqual(res["strata"], 2)

    def test_singletons_dropped(self):
        res = c.within_corr([1.0, 2.0, 3.0], [1.0, 2.0, 3.0], ["a", "b", "c"])
        self.assertIsNone(res["value"])
        self.assertEqual(res["n"], 0)


class TestPerm(unittest.TestCase):
    def test_singleton_strata_null_equals_observed(self):
        r1 = [1.0, 2.0, 3.0, 4.0, 5.0]
        r2 = [2.0, 1.0, 4.0, 3.0, 5.0]
        res = c.stratified_perm(r1, r2, ["a", "b", "c", "d", "e"], n_perm=50, seed=1)
        self.assertEqual(res["p"], 1.0)
        self.assertAlmostEqual(res["null_mean"], res["observed"])
        self.assertAlmostEqual(res["excess"], 0.0)
        self.assertEqual(res["strata_multi"], 0)

    def test_one_stratum_detects_perfect_order(self):
        r1 = [float(i) for i in range(8)]
        r2 = [float(i) * 2 for i in range(8)]
        res = c.stratified_perm(r1, r2, ["x"] * 8, n_perm=2000, seed=7)
        self.assertAlmostEqual(res["observed"], 1.0)
        self.assertLess(res["p"], 0.01)
        self.assertLess(abs(res["null_mean"]), 0.1)
        self.assertEqual(res["units_in_multi"], 8)

    def test_deterministic(self):
        r1 = [1.0, 3.0, 2.0, 5.0, 4.0, 6.0]
        r2 = [2.0, 1.0, 3.0, 6.0, 5.0, 4.0]
        k = ["a", "a", "a", "b", "b", "b"]
        self.assertEqual(c.stratified_perm(r1, r2, k, 200, 3), c.stratified_perm(r1, r2, k, 200, 3))


class TestAnalyse(unittest.TestCase):
    def _units(self):
        us = []
        # SC peakers: high rates, persistent within the type; CC: low rates, persistent too.
        for i in range(18):
            us.append(unit("SC_%d" % i, "S%d" % (i // 3), "SC", 10 + 2 * i, 11 + 2 * i))
        for i in range(14):
            us.append(unit("CC_%d" % i, "C%d" % (i // 2), "CC", i, i + 1))
        us.append(unit("FLAG", "F", "SC", 50, 50, flag=True))
        us.append(unit("SHORT", "F", "SC", 50, 50, sh2=10.0))
        return us

    def test_end_to_end_and_check(self):
        us = self._units()
        res = c.analyse(us, n_perm=1000, expect_rho=1.0, expect_n=32)
        self.assertEqual(res["q8_check"]["n"], 32)
        self.assertEqual(res["q8_check"]["status"], "exact")
        self.assertAlmostEqual(res["per_group"]["SC"]["rho"], 1.0)
        self.assertAlmostEqual(res["E1_within_type"]["value"], 1.0)
        self.assertTrue(res["grades"]["E1"]["held"])
        self.assertTrue(res["grades"]["E2"]["held"])
        self.assertEqual(res["E4_plant_perm"]["strata_multi"], 13)
        self.assertIsNotNone(res["brier"])

    def test_mismatch_flagged(self):
        res = c.analyse(self._units(), n_perm=100)
        self.assertEqual(res["q8_check"]["status"], "mismatch")
        self.assertIsNone(res["grades"]["E2"]["held"])  # fewer than 1,000 permutations


if __name__ == "__main__":
    unittest.main()
