# SPDX-License-Identifier: Apache-2.0
"""Offline tests for truth4_job helpers (no network). MV2 of Munim, Inc. Apache-2.0."""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth4_job as j  # noqa: E402
import sced_parse as sp  # noqa: E402


def doc(i, name, publish):
    return {"Document": {"ConstructedName": name, "DocID": str(i), "PublishDate": publish}}


def touch(d, name, text="x"):
    with open(os.path.join(d, name), "w", encoding="utf-8") as f:
        f.write(text)


class TestJobHelpers(unittest.TestCase):
    def test_parse_listing(self):
        obj = {"ListDocsByRptTypeRes": {"DocumentList": [
            doc(1, "a.60_Day_SCED_Disclosure.zip", "2026-01-31T04:40:00-06:00"),
            doc("x", "b.zip", "2026-01-31T04:40:00-06:00"),
            doc(3, "c.csv", "2026-01-31T04:40:00-06:00"),
            doc(4, "d.zip", "bad")]}}
        got = j.parse_listing(obj)
        self.assertEqual([g["doc_id"] for g in got], ["1"])
        self.assertEqual(j.parse_listing({}), [])

    def test_days_and_candidates(self):
        items = [{"name": "r1.60_Day_SCED_Disclosure.zip", "doc_id": "1", "publish": "2026-03-02T04:00"},
                 {"name": "s1_SUPPLEMENTAL.zip", "doc_id": "2", "publish": "2026-03-02T16:00"},
                 {"name": "r2.60_Day_SCED_Disclosure.zip", "doc_id": "3", "publish": "2026-03-04T04:00"}]
        bg = j.by_guess_day(items)
        d1 = dt.date(2026, 1, 1)
        self.assertEqual(sp.guess_op_day("2026-03-02T04:00"), d1)
        days = j.all_days(bg)
        self.assertEqual(days, [d1, dt.date(2026, 1, 2), dt.date(2026, 1, 3)])
        self.assertEqual([x["doc_id"] for x in j.candidates(bg, d1)], ["1", "2"])
        self.assertEqual([x["doc_id"] for x in j.candidates(bg, dt.date(2026, 1, 2))], ["3", "1", "2"])
        self.assertEqual(j.all_days({}), [])

    def test_seed_and_opday(self):
        idx = {"10": "gen-2025-10-01-10.csv.gz", "11": "gen-unknown-11.csv.gz"}
        self.assertEqual(j.seed_day_files(idx), {dt.date(2025, 10, 1): "gen-2025-10-01-10.csv.gz"})
        rows = [(0, "A", "SCLE90", "ON", 1.0, 1.0, "10/01/2025")] * 3 + [(0, "A", "SCLE90", "ON", 1.0, 1.0, "10/02/2025")]
        self.assertEqual(j.op_day_of(rows), dt.date(2025, 10, 1))
        self.assertIsNone(j.op_day_of([]))

    def test_names(self):
        lines = ["plant_name,cap_k_mw,resource,matched",
                 "Big Plant,500,BIG_U1,True",
                 "Big Plant,400,BIG_U2,True",
                 "Wrong Plant,100,BIG_U3,True",
                 "Other,300,OTH_U1,False"]
        self.assertEqual(j.names_from_crosswalk(lines), {"BIG": "Big Plant"})

    def test_iter_gen_rows(self):
        lines = ["SCED Time Stamp,Repeated Hour Flag,Resource Name,Resource Type,HSL,Telemetered Resource Status,"
                 "Telemetered Net Output ",
                 "01/15/2026 06:00:13,N,SJS_SJS_G1,SCLE90,85,ON,80.5",
                 "11/01/2026 01:30:00,Y,SJS_SJS_G1,SCLE90,85,OUT,",
                 "short,row"]
        rows = list(sp.iter_gen_rows(lines))
        self.assertEqual(len(rows), 2)
        e, res, typ, st, hsl, out, day = rows[0]
        self.assertEqual(dt.datetime.fromtimestamp(e, tz=sp.UTC), dt.datetime(2026, 1, 15, 12, 0, 13, tzinfo=sp.UTC))
        self.assertEqual((res, typ, st, hsl, out, day), ("SJS_SJS_G1", "SCLE90", "ON", 85.0, 80.5, "01/15/2026"))
        self.assertEqual(dt.datetime.fromtimestamp(rows[1][0], tz=sp.UTC), dt.datetime(2026, 11, 1, 7, 30, tzinfo=sp.UTC))
        self.assertIsNone(rows[1][5])


class TestCacheResume(unittest.TestCase):
    def test_doc_id_of(self):
        self.assertEqual(j.doc_id_of("gen-2025-10-01-123.csv.gz"), "123")
        self.assertEqual(j.doc_id_of("gen-unknown-11.csv.gz"), "11")
        self.assertIsNone(j.doc_id_of("gen-2025-10-01-123.csv.gz.part"))
        self.assertIsNone(j.doc_id_of("index.json"))
        self.assertIsNone(j.doc_id_of("gen-2025-10-01-abc.csv.gz"))

    def test_corrupt_index_is_rebuilt(self):
        with tempfile.TemporaryDirectory() as d:
            touch(d, "index.json", '{"10": "gen-2025-10-01-10.cs')
            touch(d, "gen-2025-10-01-10.csv.gz")
            touch(d, "gen-unknown-11.csv.gz")
            touch(d, "gen-2025-10-02-12.csv.gz.part")
            touch(d, "other.txt")
            idx, note = j.load_index(d)
            self.assertEqual(idx, {"10": "gen-2025-10-01-10.csv.gz", "11": "gen-unknown-11.csv.gz"})
            self.assertIn("unreadable", note)
            self.assertEqual(j.seed_day_files(idx), {dt.date(2025, 10, 1): "gen-2025-10-01-10.csv.gz"})

    def test_index_merged_with_files(self):
        with tempfile.TemporaryDirectory() as d:
            touch(d, "index.json", json.dumps({"10": "gen-2025-10-01-10.csv.gz", "99": "gen-2025-10-09-99.csv.gz"}))
            touch(d, "gen-2025-10-01-10.csv.gz")
            touch(d, "gen-2025-10-03-13.csv.gz")
            idx, note = j.load_index(d)
            self.assertEqual(idx, {"10": "gen-2025-10-01-10.csv.gz", "13": "gen-2025-10-03-13.csv.gz"})
            self.assertIn("1 added", note)
            self.assertIn("1 dropped", note)

    def test_save_roundtrip_and_empty(self):
        with tempfile.TemporaryDirectory() as d:
            idx, note = j.load_index(d)
            self.assertEqual(idx, {})
            touch(d, "gen-2025-10-01-10.csv.gz")
            j.save_index(d, {"10": "gen-2025-10-01-10.csv.gz"})
            self.assertFalse(os.path.exists(os.path.join(d, "index.json.part")))
            idx, note = j.load_index(d)
            self.assertEqual(idx, {"10": "gen-2025-10-01-10.csv.gz"})
            self.assertTrue(note.startswith("index read"))
        self.assertEqual(j.load_index(os.path.join(tempfile.gettempdir(), "mv2-no-such-dir-truth4"))[0], {})


if __name__ == "__main__":
    unittest.main()
