# SPDX-License-Identifier: Apache-2.0
"""truth-3 name-check sensitivity (ungraded; NOT part of the pre-registered grading).

The truth-3 crosswalk matches EPA units to ERCOT resources by hourly output correlation only.
A spot-check of the truth3-v1 crosswalk by station name (2026-12-27, made BEFORE any trip label
of any window existed: v1 was stopped while reading the event files) found 7 matched units whose
ERCOT resource clearly belongs to another plant. They are listed, with reasons, in
truth3_namecheck_units.csv. This script recomputes F = FAIL / (FAIL + SHUT) per window and the
six predictions with those units' trips left out (as UNMATCHED trips already are). The graded
numbers stay the ones in truth3.json; this file only shows whether they depend on those matches.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.

    python truth3_namecheck.py --out-dir OUT
"""
import argparse
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import truth3_core as t3  # noqa: E402


def key(row):
    return (str(row["plant_id_eia"]).strip(), str(row["unit"]).strip())


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def read_units(path):
    return {key(r) for r in read_csv(path)}


def adjusted_x1(cross_rows, drop):
    num = den = 0.0
    for r in cross_rows:
        cap = float(r["cap_k_mw"])
        den += cap
        if str(r["matched"]).strip() == "True" and key(r) not in drop:
            num += cap
    return num / den if den else None


def sensitivity(trips, cross_rows, drop, peak_days, x6):
    """trips, cross_rows: rows as read from truth3_trips.csv and crosswalk.csv.
    drop: {(plant_id_eia, unit)}; peak_days: {window: set of 'YYYY-MM-DD'}; x6: {window: r}."""
    kept = [t for t in trips if key(t) not in drop]

    def labs(rows, wins, pred=None):
        return [t["label"] for t in rows if t["window"] in wins and (pred is None or pred(t))]

    def is_peak(t):
        return t["trip_start_utc"][:10] in peak_days.get(t["window"], ())

    out = {"dropped_units": sorted("%s/%s" % k for k in drop),
           "dropped_trips": len(trips) - len(kept),
           "x1_share_name_checked": adjusted_x1(cross_rows, drop),
           "windows": {}}
    for w in t3.WINDOWS:
        out["windows"][w] = {"all": list(t3.f_share(labs(trips, (w,)))),
                             "name_checked": list(t3.f_share(labs(kept, (w,))))}
    s = t3.score(out["x1_share_name_checked"], labs(kept, t3.EVENTS), labs(kept, t3.CONTROLS),
                 labs(kept, t3.EVENTS, is_peak), x6)
    out["predictions_name_checked"] = {k: {"value": v["value"], "n": v.get("n"), "held": v["held"]}
                                       for k, v in s.items()}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--units", default=os.path.join(HERE, "truth3_namecheck_units.csv"))
    a = ap.parse_args()
    with open(os.path.join(a.out_dir, "truth3.json"), encoding="utf-8") as f:
        res = json.load(f)
    trips = read_csv(os.path.join(a.out_dir, "truth3_trips.csv"))
    cross = read_csv(os.path.join(a.out_dir, "crosswalk.csv"))
    peak = {w: set(v) for w, v in (res.get("peak_days") or {}).items()}
    out = sensitivity(trips, cross, read_units(a.units), peak, res.get("x6_r") or {})
    out["note"] = ("Ungraded sensitivity. Units dropped were chosen on 2026-12-27 from station names in the "
                   "truth3-v1 crosswalk before any trip label existed; graded results are in truth3.json.")
    with open(os.path.join(a.out_dir, "truth3_namecheck.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
