# SPDX-License-Identifier: Apache-2.0
"""Offline tests for truth3_job helpers (no network). MV2 of Munim, Inc. Made with AI agents
working in MV2's name. Apache-2.0."""
import datetime as dt
import io
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth3_job as job  # noqa: E402


def make_zip(members):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
    return buf.getvalue()


class TestHelpers(unittest.TestCase):
    def test_compact_roundtrip(self):
        rows = [(1737187215, "ALPHA_CT1", "SCGT90", "OUT", 150.0, None, "01/18/2025"),
                (1737187215, "BETA_W1", "WIND", "ON", None, 12.5, "01/18/2025")]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.csv.gz")
            job.write_compact(p, rows)
            self.assertEqual(job.read_compact(p), rows)

    def test_op_day(self):
        rows = [(0, "a", "t", "ON", 0.0, 0.0, "01/18/2025")] * 3 + [(0, "a", "t", "ON", 0.0, 0.0, "01/19/2025")]
        self.assertEqual(job.op_day_of(rows), dt.date(2025, 1, 18))
        self.assertIsNone(job.op_day_of([]))

    def test_gen_member(self):
        z = zipfile.ZipFile(io.BytesIO(make_zip({"60d_ESR_Data_in_SCED-x.csv": "a",
                                                 "60d_SCED_Gen_Resource_Data-x.csv": "b"})))
        zf, info = job.gen_member(z)
        self.assertEqual(info.filename, "60d_SCED_Gen_Resource_Data-x.csv")
        inner = make_zip({"60d_SCED_Gen_Resource_Data-y.csv": "c"})
        z2 = zipfile.ZipFile(io.BytesIO(make_zip({"inner.zip": inner, "other.csv": "d"})))
        zf2, info2 = job.gen_member(z2)
        self.assertEqual(info2.filename, "60d_SCED_Gen_Resource_Data-y.csv")
        with zf2.open(info2) as f:
            self.assertEqual(f.read(), b"c")
        self.assertIsNone(job.gen_member(zipfile.ZipFile(io.BytesIO(make_zip({"x.csv": "e"})))))


if __name__ == "__main__":
    unittest.main()
