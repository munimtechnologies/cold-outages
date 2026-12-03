# SPDX-License-Identifier: Apache-2.0
"""Hand-checked tests for truth2_core (truth-2), written before any NP1-346-ER file
was read. MV2 of Munim, Inc. Made with AI agents working in MV2's name. Apache-2.0."""
import datetime as dt
import io
import os
import sys
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth2_core as c  # noqa: E402

UTC = dt.timezone.utc
D = dt.date


def z(y, m, d, h=0, mi=0):
    return dt.datetime(y, m, d, h, mi, tzinfo=UTC)


# ---------------------------------------------------------------- a tiny daily file built by hand
HEADER = ["Resource Name", "Resource Unit Code", "Fuel Type", "Outage Type", "Available MW Maximum",
          "Available MW During Outage", "Effective MW Reduction Due To Outage", "Actual Outage Start",
          "Planned End Date", "Actual End Date", "Nature Of Work"]
OLD_HEADER = ["Resource Name", "Resource Unit Code", "Fuel Type", "Outage Type", "Available MW Maximum",
              "Available MW During Outage", "Effective MW Reduction Due To Outage", "Actual Outage Start",
              "Return to Service Date", "Nature Of Work"]
SHEET_ROWS = [
    ["Unplanned Resource Outages Report"],
    [],
    ["Current As Of: 12/22/2022 05:00:00"],
    [],
    HEADER,
    ["PLANT A UNIT 1", "PLA_U1", "GAS", "FORCED", 500, 0, 500, "12/22/2022 06:00", "12/25/2022 12:00", None,
     "Frozen instrumentation"],
    ["COAL B", "CB_1", "COAL", "Forced Derate", 600, 300, 300, 44917.5, None, None, "Fuel"],
    ["WIND C", "WC_1", "WIND", "FORCED", 200, 0, 200, "12/23/2022 01:00", None, None, "Icing"],
    ["End of Report"],
]


def col_letter(i):
    return chr(65 + i)


def build_xlsx(sheets):
    shared, sidx = [], {}

    def sheet_xml(rows):
        out = []
        for ri, row in enumerate(rows):
            cells = []
            for ci, v in enumerate(row):
                if v is None:
                    continue
                ref = "%s%d" % (col_letter(ci), ri + 1)
                if isinstance(v, str):
                    if v not in sidx:
                        sidx[v] = len(shared)
                        shared.append(v)
                    cells.append('<c r="%s" t="s"><v>%d</v></c>' % (ref, sidx[v]))
                else:
                    cells.append('<c r="%s"><v>%r</v></c>' % (ref, v))
            out.append('<row r="%d">%s</row>' % (ri + 1, "".join(cells)))
        return ('<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/'
                'spreadsheetml/2006/main"><sheetData>%s</sheetData></worksheet>' % "".join(out))

    bodies = [sheet_xml(rows) for _, rows in sheets]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("xl/workbook.xml",
                    '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/'
                    'spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
                    'relationships"><sheets>%s</sheets></workbook>' % "".join(
                        '<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (n, i + 1, i + 1)
                        for i, (n, _) in enumerate(sheets)))
        zf.writestr("xl/_rels/workbook.xml.rels",
                    '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/'
                    'package/2006/relationships">%s</Relationships>' % "".join(
                        '<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                        'relationships/worksheet" Target="worksheets/sheet%d.xml"/>' % (i + 1, i + 1)
                        for i in range(len(sheets))))
        for i, body in enumerate(bodies):
            zf.writestr("xl/worksheets/sheet%d.xml" % (i + 1), body)
        zf.writestr("xl/sharedStrings.xml",
                    '<?xml version="1.0" encoding="UTF-8"?><sst xmlns="http://schemas.openxmlformats.org/'
                    'spreadsheetml/2006/main">%s</sst>' % "".join(
                        "<si><t>%s</t></si>" % s.replace("&", "&amp;").replace("<", "&lt;") for s in shared))
    return buf.getvalue()


def daily_zip(xlsx_name, xlsx_bytes):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(xlsx_name, xlsx_bytes)
    return buf.getvalue()


# ---------------------------------------------------------------- records and trips for matching
def rec(unit, fclass, forced, mx, av, red, start, end=None):
    return {"unit": unit, "fclass": fclass, "forced": forced, "mw_max": mx, "mw_avail": av, "mw_red": red,
            "start_utc": start, "end_utc": end}


def records():
    return [
        rec("R0", "gas", True, 500.0, 0.0, 500.0, z(2022, 12, 22, 12, 30)),                       # eligible
        rec("R1", "gas", True, 450.0, 0.0, 450.0, z(2022, 12, 22, 12), z(2022, 12, 22, 13)),     # eligible
        rec("R2", "coal", True, 600.0, 300.0, 300.0, z(2022, 12, 22, 18)),                       # derate
        rec("R3", "gas", False, 300.0, 0.0, 300.0, z(2022, 12, 25, 0)),                          # maintenance
        rec("R4", "gas", True, 400.0, 0.0, 400.0, z(2022, 12, 26, 10)),                          # eligible, no trip
        rec("R5", None, True, 200.0, 0.0, 200.0, z(2022, 12, 22, 12)),                           # wind
    ]


def trips():
    return [
        {"unit": "t0", "fclass": "gas", "cap": 500.0, "start_utc": z(2022, 12, 22, 12)},
        {"unit": "t1", "fclass": "gas", "cap": 480.0, "start_utc": z(2022, 12, 22, 13)},
        {"unit": "t2", "fclass": "coal", "cap": 600.0, "start_utc": z(2022, 12, 22, 20)},
        {"unit": "t3", "fclass": "gas", "cap": 50.0, "start_utc": z(2022, 12, 23, 0)},
        {"unit": "t4", "fclass": "oil", "cap": 30.0, "start_utc": z(2022, 12, 24, 0)},
        {"unit": "t5", "fclass": "gas", "cap": 20.0, "start_utc": z(2022, 12, 22, 12)},    # under 25 MW
        {"unit": "t6", "fclass": "gas", "cap": 500.0, "start_utc": z(2022, 12, 20, 12)},   # before window
        {"unit": "t7", "fclass": "other", "cap": 300.0, "start_utc": z(2022, 12, 22, 12)},  # not fossil
    ]


W = c.EVENTS["E2022"]


class TestCells(unittest.TestCase):
    def test_parse_local(self):
        self.assertEqual(c.parse_local("12/22/2022 06:00"), dt.datetime(2022, 12, 22, 6, 0))
        self.assertEqual(c.parse_local("12/22/2022 6:05 PM"), dt.datetime(2022, 12, 22, 18, 5))
        self.assertEqual(c.parse_local("2022-12-22 06:00:00"), dt.datetime(2022, 12, 22, 6, 0))
        self.assertEqual(c.parse_local(44917.5), dt.datetime(2022, 12, 22, 12, 0))
        self.assertIsNone(c.parse_local("End of Report"))
        self.assertIsNone(c.parse_local(None))
        self.assertIsNone(c.parse_local(12))

    def test_central_offset(self):
        self.assertEqual(c._nth_sunday(2023, 3, 2), D(2023, 3, 12))
        self.assertEqual(c._nth_sunday(2023, 11, 1), D(2023, 11, 5))
        self.assertEqual(c.central_offset_h(dt.datetime(2022, 12, 22, 12)), 6)
        self.assertEqual(c.central_offset_h(dt.datetime(2023, 7, 1, 12)), 5)
        self.assertEqual(c.central_offset_h(dt.datetime(2023, 3, 12, 1, 59)), 6)
        self.assertEqual(c.central_offset_h(dt.datetime(2023, 3, 12, 2, 30)), 6)
        self.assertEqual(c.central_offset_h(dt.datetime(2023, 3, 12, 3, 0)), 5)
        self.assertEqual(c.central_offset_h(dt.datetime(2023, 11, 5, 1, 30)), 5)
        self.assertEqual(c.central_offset_h(dt.datetime(2023, 11, 5, 2, 0)), 6)
        self.assertEqual(c.local_to_utc(dt.datetime(2022, 12, 22, 6)), z(2022, 12, 22, 12))
        self.assertEqual(c.local_to_utc(dt.datetime(2023, 7, 1, 6)), z(2023, 7, 1, 11))
        self.assertIsNone(c.local_to_utc(None))

    def test_fuel_class(self):
        self.assertEqual(c.fuel_class("GAS"), "gas")
        self.assertEqual(c.fuel_class("Natural Gas"), "gas")
        self.assertEqual(c.fuel_class("Combined Cycle"), "gas")
        self.assertEqual(c.fuel_class("CCGT90"), "gas")
        self.assertEqual(c.fuel_class("SCGT90"), "gas")
        self.assertEqual(c.fuel_class("COAL"), "coal")
        self.assertEqual(c.fuel_class("Lignite"), "coal")
        self.assertEqual(c.fuel_class("CLLIG"), "coal")
        self.assertEqual(c.fuel_class("Fuel Oil"), "oil")
        self.assertEqual(c.fuel_class("DFO"), "oil")
        for x in ("WIND", "SOLAR", "NUCLEAR", "HYDRO", "PWRSTR", "Energy Storage", "OTHER", "", None):
            self.assertIsNone(c.fuel_class(x), x)

    def test_is_forced(self):
        self.assertTrue(c.is_forced("FORCED"))
        self.assertTrue(c.is_forced("Forced Derate"))
        self.assertTrue(c.is_forced("FE"))
        self.assertFalse(c.is_forced("MAINTENANCE"))
        self.assertFalse(c.is_forced("Maintenance (M1)"))
        self.assertFalse(c.is_forced(None))

    def test_header(self):
        m = c.map_header(HEADER)
        self.assertEqual(m, {"name": 0, "unit_code": 1, "fuel": 2, "otype": 3, "mw_max": 4, "mw_avail": 5,
                             "mw_red": 6, "start": 7, "planned_end": 8, "actual_end": 9, "work": 10})
        self.assertTrue(c.header_ok(m))
        self.assertEqual(c.map_header(OLD_HEADER)["rts"], 8)
        self.assertTrue(c.header_ok(c.map_header(OLD_HEADER)))
        self.assertFalse(c.header_ok(c.map_header(["Unplanned Resource Outages Report"])))
        self.assertFalse(c.header_ok(c.map_header(["Current As Of: 12/22/2022 05:00:00"])))

    def test_old_format_record(self):
        m = c.map_header(OLD_HEADER)
        r = c.make_record(["X", "X_1", "Natural Gas", "Forced", 100, 0, None, "12/22/2022 06:00",
                           "12/23/2022 06:00", "Cold"], m)
        self.assertEqual(r["mw_red"], 100.0)
        self.assertEqual(r["end_utc"], z(2022, 12, 23, 12))
        self.assertEqual(r["fclass"], "gas")
        self.assertTrue(r["forced"])

    def test_posting_and_snapshot(self):
        self.assertEqual(c.posting_date("UnplannedResOutage_20221224.xlsx"), D(2022, 12, 24))
        self.assertEqual(c.posting_date("rpt.00022912.0000000000000000.20261202.050059247.UnplannedResOutage.zip"),
                         D(2026, 12, 2))
        self.assertEqual(c.posting_date("notes.txt", "x/y/x_20230127.xlsx"), D(2023, 1, 27))
        self.assertIsNone(c.posting_date("abc", None))
        self.assertEqual(c.snapshot_day(D(2022, 12, 26)), D(2022, 12, 22))
        self.assertEqual(c.snapshot_day(D(2023, 1, 26)), D(2023, 1, 22))
        self.assertEqual(c.snapshot_day(D(2023, 1, 27)), D(2023, 1, 24))
        self.assertEqual(c.snapshot_day(D(2026, 12, 2)), D(2026, 11, 29))


class TestFile(unittest.TestCase):
    def test_load_snapshot(self):
        xb = build_xlsx([("Unplanned Resource Outages", SHEET_ROWS)])
        data = daily_zip("UnplannedResOutage_20221226.xlsx", xb)
        recs, infos = c.load_snapshot(data, "rpt.00022912.0000000000000000.20221226.050012345.UnplannedResOutage.zip")
        self.assertEqual(len(infos), 1)
        info = infos[0]
        self.assertEqual(info["posted"], "2022-12-26")
        self.assertEqual(info["snap_day"], "2022-12-22")
        self.assertEqual(info["sheets"][0]["header_row"], 4)
        self.assertTrue(info["sheets"][0]["starts_with_resource_name"])
        self.assertEqual(info["sheets"][0]["header"], HEADER)
        self.assertEqual(len(recs), 3)
        a, b, w = recs
        self.assertEqual(a["unit"], "PLA_U1")
        self.assertEqual(a["start_utc"], z(2022, 12, 22, 12))
        self.assertEqual(a["end_utc"], z(2022, 12, 25, 18))
        self.assertEqual((a["fclass"], a["forced"], a["mw_max"], a["mw_avail"], a["mw_red"]),
                         ("gas", True, 500.0, 0.0, 500.0))
        self.assertEqual(a["work"], "FROZEN INSTRUMENTATION")
        self.assertEqual(a["snap_day"], D(2022, 12, 22))
        self.assertEqual(b["start_utc"], z(2022, 12, 22, 18))
        self.assertIsNone(b["end_utc"])
        self.assertEqual((b["fclass"], b["forced"], b["mw_red"]), ("coal", True, 300.0))
        self.assertIsNone(w["fclass"])
        self.assertEqual(c.distinct(recs, "fuel"), {"COAL": 1, "GAS": 1, "WIND": 1})
        self.assertEqual(c.distinct(recs, "otype"), {"FORCED": 2, "FORCED DERATE": 1})
        self.assertTrue(c.eligible(a, W))
        self.assertFalse(c.eligible(b, W))
        self.assertFalse(c.eligible(w, W))

    def test_bare_xlsx(self):
        xb = build_xlsx([("Notes", [["nothing here"]]), ("Unplanned Resource Outages", SHEET_ROWS)])
        recs, infos = c.load_snapshot(xb, "UnplannedResOutage_20230201.xlsx")
        self.assertEqual(len(recs), 3)
        self.assertIsNone(infos[0]["sheets"][0]["header_row"])
        self.assertEqual(recs[0]["snap_day"], D(2023, 1, 29))

    def test_select_and_dedupe(self):
        def r(unit, start, end, snap, posted):
            return {"unit": unit, "start_utc": start, "end_utc": end, "snap_day": snap, "posted": posted}
        recs = [
            r("U1", z(2022, 12, 22, 12), None, D(2022, 12, 22), D(2022, 12, 26)),
            r("U1", z(2022, 12, 22, 12), z(2022, 12, 23), D(2022, 12, 23), D(2022, 12, 27)),
            r("U2", z(2022, 11, 1), z(2022, 11, 20), D(2022, 12, 22), D(2022, 12, 26)),   # ended long before
            r("U3", z(2022, 12, 25), None, D(2022, 12, 31), D(2023, 1, 4)),               # snapshot too late
            r("U4", z(2022, 12, 19), None, D(2022, 12, 20), D(2022, 12, 24)),
        ]
        self.assertEqual(c.snapshot_days(W), (D(2022, 12, 20), D(2022, 12, 30)))
        out = c.select_and_dedupe(recs, W)
        self.assertEqual([x["unit"] for x in out], ["U4", "U1"])
        self.assertEqual(out[1]["end_utc"], z(2022, 12, 23))
        self.assertEqual(out[1]["n_snap"], 2)
        self.assertEqual(out[0]["n_snap"], 1)


class TestMatching(unittest.TestCase):
    def test_event_trips_and_eligible(self):
        self.assertEqual([t["unit"] for t in c.event_trips(trips(), W)], ["t0", "t1", "t2", "t3", "t4"])
        self.assertEqual([x["unit"] for x in records() if c.eligible(x, W)], ["R0", "R1", "R4"])

    def test_match(self):
        r, t = records(), trips()
        self.assertEqual(c.match(t, r), [(0, 1), (1, 0), (2, 2)])
        self.assertEqual(c.match(t, r, tol_h=1.0), [(0, 1), (1, 0)])
        self.assertEqual(c.match(t, r, tol_h=0.25), [(0, 1)])

    def test_ratio(self):
        self.assertTrue(c.ratio_ok(125, 500))
        self.assertFalse(c.ratio_ok(124, 500))
        self.assertTrue(c.ratio_ok(2000, 500))
        self.assertFalse(c.ratio_ok(2001, 500))
        self.assertFalse(c.ratio_ok(None, 500))
        self.assertFalse(c.ratio_ok(0, 500))

    def test_event_scores(self):
        ctrl = [rec("C0", "gas", True, 500.0, 0.0, 500.0, z(2023, 12, 21, 13))]
        e = c.event_scores(trips(), records(), W, control_recs=ctrl, control_shift_d=364)
        self.assertEqual((e["n_trips"], e["matched"], e["n_eligible"], e["recalled"]), (5, 3, 3, 2))
        self.assertAlmostEqual(e["precision"], 0.6)
        self.assertAlmostEqual(e["recall"], 2 / 3)
        self.assertEqual(e["placebo_matched"], 1)
        self.assertAlmostEqual(e["placebo_precision"], 0.2)
        self.assertEqual((e["n_large"], len(e["large_unmatched"]), e["U"]), (3, 0, 0.0))
        no_coal = [x for x in records() if x["unit"] != "R2"]
        n, um = c.unmatched_large(c.event_trips(trips(), W), no_coal)
        self.assertEqual((n, [t["unit"] for t in um]), (3, ["t2"]))
        e2 = c.event_scores(trips(), records(), W)
        self.assertIsNone(e2["placebo_precision"])

    def test_shift_records(self):
        s = c.shift_records([rec("C0", "gas", True, 1.0, 0.0, 1.0, z(2023, 12, 21, 13), z(2023, 12, 22))],
                            -24.0 * 364)
        self.assertEqual(s[0]["start_utc"], z(2022, 12, 22, 13))
        self.assertEqual(s[0]["end_utc"], z(2022, 12, 23))

    def test_curve(self):
        hours = [z(2022, 12, 22, 11), z(2022, 12, 22, 12), z(2022, 12, 22, 13), z(2022, 12, 22, 18)]
        self.assertEqual(c.o_curve(records(), hours, W[1]), [0.0, 450.0, 500.0, 800.0])

    def test_pearson(self):
        self.assertAlmostEqual(c.pearson([1, 2, 3], [2, 4, 6]), 1.0)
        self.assertIsNone(c.pearson([1, 1, 1], [1, 2, 3]))
        self.assertIsNone(c.pearson([1, 2], [1, 2]))

    def test_controls(self):
        self.assertEqual(c.choose_control("E2022"), (364, (z(2023, 12, 20), z(2023, 12, 26))))
        self.assertEqual(c.choose_control("E2025"), (-728, (z(2023, 1, 6), z(2023, 1, 28))))
        self.assertEqual(c.choose_control("E2026"), (-728, (z(2024, 1, 25), z(2024, 2, 6))))


def ev(**over):
    base = {"n_trips": 40, "precision": 0.7, "placebo_precision": 0.1, "n_eligible": 25, "recall": 0.5,
            "r": 0.8, "n_large": 12, "U": 0.3}
    out = {k: dict(base) for k in c.TRUTH2_EVENTS}
    out["E2026"]["U"] = 0.2
    for key, val in over.items():
        e, f = key.split("__")
        out[e][f] = val
    return out


class TestScore(unittest.TestCase):
    def test_all_hold(self):
        self.assertEqual(c.score(ev()), {"W1": True, "W2": True, "W3": True, "W4": True, "W5": True})

    def test_fail(self):
        s = c.score(ev(E2025__precision=0.59, E2022__placebo_precision=0.4, E2026__recall=0.39,
                       E2022__r=0.69, E2026__U=0.3))
        self.assertEqual(s, {"W1": False, "W2": False, "W3": False, "W4": False, "W5": False})

    def test_not_scorable(self):
        s = c.score(ev(E2025__n_trips=29, E2026__n_eligible=19, E2025__r=None, E2022__n_large=9))
        self.assertEqual(s, {"W1": None, "W2": None, "W3": None, "W4": None, "W5": None})

    def test_zero_placebo(self):
        self.assertTrue(c.score(ev(E2025__placebo_precision=0.0))["W2"])
        self.assertFalse(c.score(ev(E2025__placebo_precision=0.0, E2025__precision=0.0))["W2"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
