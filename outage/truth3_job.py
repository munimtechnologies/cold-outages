# SPDX-License-Identifier: Apache-2.0
"""truth-3 job: label every EPA (CEMS) trip at an ERCOT fossil unit in January 2025, Winter
2026 (Fern) and two -28-day control windows as FAIL / SHUT / OTHER with ERCOT's own
telemetered resource status from the public 60-Day SCED Disclosure (NP3-965-ER), and grade the six
predictions of docs/truth3-plan.md (Pre-registration id: truth-3) once.

Order (as pre-registered): wait until the plan is on main; tests run before this script;
read SCED files of the calibration window K only; write the crosswalk to disk; only then open
the event and control SCED files.

Data, all public without login: Catalyst Cooperative's PUDL nightly build (CC BY 4.0) of EPA
CEMS hourly data and EIA-860; ERCOT's 60-Day SCED Disclosure Reports. The trip rule is
outage-1's, imported unchanged from outage/outage_core.py at commit 38751aa.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.

    python truth3_job.py --data-dir DATA --out-dir OUT --wait-for URL --token TEXT
"""
import argparse
import collections
import csv
import datetime as dt
import gzip
import hashlib
import io
import json
import os
import sys
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import truth3_core as t3  # noqa: E402

COMMIT = "38751aa6a640594f63f5cf508df44f099207cdfa"
RAW = "https://raw.githubusercontent.com/munimtechnologies/cold-outages/%s/outage/%s"
LISTING_URL = "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=13052"
DOWNLOAD_URL = "https://www.ercot.com/misdownload/servlets/mirDownload?doclookupId={doc_id}"
UA = {"User-Agent": "mv2-cold-outages-truth3/1.0 (MV2 of Munim, Inc.; mv2@munimtech.com)"}
PLAN_URL = "https://raw.githubusercontent.com/munimtechnologies/cold-outages/main/docs/truth3-plan.md"
PLAN_TOKEN = "Pre-registration id: truth-3."
LOOKBACK_H = 30 * 24
TAIL_H = 6

EXECUTION_CHOICES = [
    "SCED files hold every SCED run (about every 5 minutes), not one run per 15 minutes as the plan "
    "says; all runs are used. A label looks for any status in its window, so more runs can only add statuses.",
    "Hourly SCED values are means over the SCED runs whose UTC timestamp falls in the hour (floor).",
    "Crosswalk r uses hours where a CEMS row exists and the resource has SCED rows, and needs at least 24 such hours.",
    "X1 denominator: ERCOT-area CEMS units with any CEMS row in K and a K capability >= 25 MW "
    "(outage-1's 95th-percentile rule applied to K hours).",
    "ERCOT membership: outage-1's 'ERCOT' area with the EIA balancing authority of the window's start year; "
    "only CEMS rows with state TX are read.",
    "Trip detection: outage_core.detect with outage-1 defaults; 30-day look-back and 6-hour tail per window; "
    "CEMS hours without a row count as 0 MW, exactly as outage-1.",
    "Trips at units not in the crosswalk, or not matched, are labelled UNMATCHED and left out of F.",
    "Peak days and X6 use hours with at least one SCED run; X6 is Pearson r over the window's hours.",
    "SCED postings are picked by publish date minus 60 days; a missing day is retried with the postings of the "
    "neighbouring guessed days; the operating day used is the one written in the file.",
]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def http_get(url, timeout=300, tries=5):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            last = e
            log("retry", k + 1, url, e)
            time.sleep(5 * 2 ** k)
    raise last


def wait_for(url, token, minutes):
    deadline = time.time() + minutes * 60
    while True:
        try:
            if token in http_get(url, timeout=60, tries=1).decode("utf-8", "replace"):
                log("plan live:", url)
                return True
        except Exception as e:  # noqa: BLE001
            log("plan check failed:", e)
        if time.time() > deadline:
            log("plan not live after", minutes, "minutes; stopping")
            return False
        time.sleep(300)


def load_outage_modules(dirpath):
    os.makedirs(dirpath, exist_ok=True)
    shas = {}
    for name in ("outage_core.py", "outage_job.py"):
        data = http_get(RAW % (COMMIT, name))
        with open(os.path.join(dirpath, name), "wb") as f:
            f.write(data)
        shas[name] = hashlib.sha256(data).hexdigest()
    sys.path.insert(0, dirpath)
    import outage_core  # noqa: E402
    import outage_job  # noqa: E402
    return outage_core, outage_job, shas


# ---------------------------------------------------------------- SCED

def list_postings():
    obj = json.loads(http_get(LISTING_URL).decode("utf-8"))
    out = []
    for entry in (obj or {}).get("ListDocsByRptTypeRes", {}).get("DocumentList", []) or []:
        doc = (entry or {}).get("Document") or {}
        name = str(doc.get("ConstructedName", ""))
        doc_id = str(doc.get("DocID", ""))
        publish = str(doc.get("PublishDate", ""))
        if not doc_id.isdigit() or len(publish) < 10 or not name.endswith(".zip"):
            continue
        try:
            t3.guess_op_day(publish)
        except ValueError:
            continue
        out.append({"name": name, "doc_id": doc_id, "publish": publish})
    return out


def gen_member(zf):
    """(ZipFile, info) of the generation-resource CSV, descending into inner zips."""
    for info in zf.infolist():
        low = info.filename.lower()
        if "gen_resource_data" in low and low.endswith(".csv"):
            return zf, info
    for info in zf.infolist():
        if info.filename.lower().endswith(".zip"):
            with zf.open(info) as f:
                inner = zipfile.ZipFile(io.BytesIO(f.read()))
            got = gen_member(inner)
            if got:
                return got
    return None


def read_compact(path):
    rows = []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        for r in csv.reader(f):
            rows.append((int(r[0]), r[1], r[2], r[3], t3.to_float(r[4]), t3.to_float(r[5]), r[6]))
    return rows


def write_compact(path, rows):
    tmp = path + ".part"
    with gzip.open(tmp, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        for e, res, typ, st, hsl, out, day in rows:
            w.writerow([e, res, typ, st, "" if hsl is None else hsl, "" if out is None else out, day])
    os.replace(tmp, path)


def op_day_of(rows):
    c = collections.Counter(r[6] for r in rows)
    if not c:
        return None
    return dt.datetime.strptime(c.most_common(1)[0][0], "%m/%d/%Y").date()


def load_posting(item, sdir, index):
    """Rows of one posting (cached as a compact gzip CSV; the zip is never kept)."""
    fname = index.get(item["doc_id"])
    if fname and os.path.exists(os.path.join(sdir, fname)):
        return read_compact(os.path.join(sdir, fname))
    data = http_get(DOWNLOAD_URL.format(doc_id=item["doc_id"]), timeout=900)
    if data[:2] != b"PK":
        raise IOError("not a zip: %r" % data[:120])
    got = gen_member(zipfile.ZipFile(io.BytesIO(data)))
    if not got:
        raise IOError("no generation-resource CSV in %s" % item["name"])
    zf, info = got
    with zf.open(info) as fb:
        rows = list(t3.iter_gen_rows(io.TextIOWrapper(fb, encoding="utf-8-sig", newline="")))
    del data
    day = op_day_of(rows)
    fname = "gen-%s-%s.csv.gz" % (day.isoformat() if day else "unknown", item["doc_id"])
    write_compact(os.path.join(sdir, fname), rows)
    index[item["doc_id"]] = fname
    with open(os.path.join(sdir, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=0, sort_keys=True)
    time.sleep(1)
    return rows


def fetch_days(items, wanted, agg, sdir, index, stage, coverage):
    """Feed the generation rows of every wanted operating day, in time order."""
    by_guess = collections.defaultdict(list)
    for it in items:
        by_guess[t3.guess_op_day(it["publish"])].append(it)
    wanted = sorted(set(wanted))
    wanted_set = set(wanted)
    fed, tried, late = set(), set(), []

    def try_items(cands, is_late):
        for it in sorted(cands, key=lambda x: x["publish"], reverse=True):
            if it["doc_id"] in tried:
                continue
            tried.add(it["doc_id"])
            try:
                rows = load_posting(it, sdir, index)
            except Exception as e:  # noqa: BLE001
                log(stage, "posting failed", it["name"], e)
                coverage["errors"].append({"stage": stage, "posting": it["name"], "error": str(e)[:300]})
                continue
            day = op_day_of(rows)
            log(stage, "posting", it["name"], "op day", day, "rows", len(rows))
            if day in wanted_set and day not in fed:
                agg.feed(rows)          # fed at once, in day order, so memory stays small
                fed.add(day)
                if is_late:
                    late.append(day.isoformat())
                return day
        return None

    for day in wanted:                  # pass 1: posting date minus 60 days
        if day not in fed:
            try_items(by_guess.get(day, []), False)
    for day in wanted:                  # pass 2: neighbouring guesses for days still missing
        if day not in fed:
            try_items(by_guess.get(day - dt.timedelta(days=1), []) +
                      by_guess.get(day + dt.timedelta(days=1), []), True)
    coverage[stage] = {"wanted": len(wanted), "fed": len(fed), "fed_out_of_order": late,
                       "missing": [x.isoformat() for x in wanted if x not in fed]}
    log(stage, "fed", len(fed), "of", len(wanted), "missing", coverage[stage]["missing"])


# ---------------------------------------------------------------- CEMS

class UnitStore:
    def __init__(self, wins):
        import numpy as np
        self.np = np
        self.wins = wins
        self.key, self.units, self.cap = {}, [], 4096
        self.arr = {n: np.zeros((self.cap, w["n"]), dtype=np.int16) for n, w in wins.items()}
        self.pres = np.zeros((self.cap, wins["K"]["n"]), dtype=bool)

    def gid(self, plant, unit):
        k = (plant, unit)
        g = self.key.get(k)
        if g is None:
            g = len(self.units)
            self.key[k] = g
            self.units.append(k)
            if g >= self.cap:
                np = self.np
                self.arr = {n: np.vstack([a, np.zeros(a.shape, dtype=np.int16)]) for n, a in self.arr.items()}
                self.pres = np.vstack([self.pres, np.zeros(self.pres.shape, dtype=bool)])
                self.cap *= 2
        return g


def read_cems_tx(oj, url, wins, need_years):
    import numpy as np
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    f = oj.HttpRangeFile(url)
    pf = pq.ParquetFile(f)
    md = pf.metadata
    idx = {md.row_group(0).column(i).path_in_schema: i for i in range(md.num_columns)}
    groups = []
    for g in range(md.num_row_groups):
        rg = md.row_group(g)
        st = rg.column(idx["year"]).statistics
        if st is not None and st.has_min_max and not any(int(st.min) <= y <= int(st.max) for y in need_years):
            continue
        ss = rg.column(idx["state"]).statistics if "state" in idx else None
        if ss is not None and ss.has_min_max:
            lo, hi = ss.min, ss.max
            lo = lo.decode("utf-8", "replace") if isinstance(lo, bytes) else lo
            hi = hi.decode("utf-8", "replace") if isinstance(hi, bytes) else hi
            if isinstance(lo, str) and isinstance(hi, str) and not (lo <= "TX" <= hi):
                continue
        groups.append(g)
    log("CEMS row groups to read:", len(groups), "of", md.num_row_groups, "years", sorted(need_years))
    store = UnitStore(wins)
    cols = ["plant_id_eia", "emissions_unit_id_epa", "operating_datetime_utc", "gross_load_mw", "state"]
    kept = 0
    for n, g in enumerate(groups):
        t = pf.read_row_group(g, columns=cols)
        hrs = oj.epoch_hours(t["operating_datetime_utc"])
        stc = oj.plain(t["state"])
        if isinstance(stc, pa.ChunkedArray):
            stc = stc.combine_chunks()
        tx = np.asarray(pc.fill_null(pc.equal(stc, "TX"), False).to_numpy(zero_copy_only=False), dtype=bool)
        anym = np.zeros(len(hrs), dtype=bool)
        for w in wins.values():
            anym |= (hrs >= w["h0"]) & (hrs < w["h0"] + w["n"])
        anym &= tx
        if anym.any():
            sel = np.nonzero(anym)[0]
            tt = oj.plain_table(t.take(pa.array(sel)))
            hh = hrs[sel].tolist()
            plant = pc.fill_null(tt["plant_id_eia"], -1).to_numpy().astype(np.int64).tolist()
            unit = pc.fill_null(tt["emissions_unit_id_epa"], "").to_pylist()
            load = np.nan_to_num(tt["gross_load_mw"].to_numpy().astype(np.float64), nan=0.0)
            load = np.rint(np.clip(load, 0, 32000)).astype(np.int16).tolist()
            for p, u, h, v in zip(plant, unit, hh, load):
                gi = store.gid(p, str(u))
                for name, w in wins.items():
                    k = h - w["h0"]
                    if 0 <= k < w["n"]:
                        store.arr[name][gi, k] = v
                        if name == "K":
                            store.pres[gi, k] = True
            kept += len(sel)
        if n % 50 == 0:
            log("CEMS group", n, "of", len(groups), "TX rows kept", kept, "units", len(store.units),
                "fetched MB", round(f.fetched / 1e6, 1))
    log("CEMS done; TX rows kept", kept, "units", len(store.units), "fetched MB", round(f.fetched / 1e6, 1))
    return store


# ---------------------------------------------------------------- main

def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--wait-for", default=PLAN_URL)
    ap.add_argument("--token", default=PLAN_TOKEN)
    ap.add_argument("--minutes", type=int, default=240)
    a = ap.parse_args()
    os.makedirs(a.data_dir, exist_ok=True)
    os.makedirs(a.out_dir, exist_ok=True)
    started = dt.datetime.now(t3.UTC).isoformat()
    import unittest
    res = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover(HERE, pattern="test_*.py"))
    if not res.wasSuccessful():
        log("tests failed; no data is read")
        sys.exit(2)
    if a.wait_for and not wait_for(a.wait_for, a.token, a.minutes):
        sys.exit(3)

    core, oj, shas = load_outage_modules(os.path.join(a.out_dir, "outage_src"))
    log("outage modules", shas)
    pudl = os.path.join(a.data_dir, "pudl")
    os.makedirs(pudl, exist_ok=True)
    gpath = oj.download("core_eia860__scd_generators.parquet", pudl)
    ppath = oj.download("core_eia860__scd_plants.parquet", pudl)
    spath = oj.download("core_epa__assn_eia_epacamd_subplant_ids.parquet", pudl)
    try:
        names = oj.read_names(oj.download("core_eia__entity_plants.parquet", pudl))
    except Exception as e:  # noqa: BLE001
        log("plant names unavailable:", e)
        names = {}
    ba_rows = oj.read_ba_rows(ppath)
    fuel = oj.read_fuel(gpath, spath)

    def ercot(plant, year):
        return core.in_area("ERCOT", core.ba_for_year(ba_rows.get(plant, []), year), "TX")

    # windows in epoch hours
    k0, k1 = t3.ehour(t3.K_WINDOW[0]), t3.ehour(t3.K_WINDOW[1])
    wins = {"K": {"h0": k0, "n": k1 - k0, "ws": 0, "we": k1 - k0}}
    for name, (s, e) in t3.WINDOWS.items():
        hs, he = t3.ehour(s), t3.ehour(e)
        wins[name] = {"h0": hs - LOOKBACK_H, "ws": LOOKBACK_H, "we": LOOKBACK_H + he - hs,
                      "n": LOOKBACK_H + he - hs + TAIL_H}
    need_years = set()
    for w in wins.values():
        for h in (w["h0"], w["h0"] + w["n"] - 1):
            need_years.add(dt.datetime.fromtimestamp(h * 3600, tz=t3.UTC).year)

    store = read_cems_tx(oj, oj.BASE + "core_epacems__hourly_emissions.parquet", wins, need_years)

    # ---- SCED stage A: K only
    label_ranges = [(t3.ehour(s) - 2, t3.ehour(e) + 8) for (s, e) in t3.WINDOWS.values()]
    tr = (t3.ehour(t3.WINDOWS["E2026"][0]), t3.ehour(t3.WINDOWS["E2026"][1]))
    agg = t3.SCEDAgg(k_range=(k0, k1), label_ranges=label_ranges, table_range=tr)
    sdir = os.path.join(a.data_dir, "sced")
    os.makedirs(sdir, exist_ok=True)
    ipath = os.path.join(sdir, "index.json")
    index = json.load(open(ipath, encoding="utf-8")) if os.path.exists(ipath) else {}
    items = list_postings()
    log("ERCOT postings listed:", len(items))
    coverage = {"errors": [], "postings_listed": len(items)}
    fetch_days(items, t3.wanted_op_days(*t3.K_WINDOW), agg, sdir, index, "K", coverage)

    # ---- crosswalk from K, written before any event/control SCED file is opened
    k_hours = list(range(k0, k1))
    fossil = sorted(r for r in agg.k_sum if t3.is_fossil(agg.types.get(r, "")))
    sced = {r: agg.hourly_mean_output(r, k_hours) for r in fossil}
    log("crosswalk: fossil SCED resources with K output:", len(sced))
    cross, cross_rows, num, den = {}, [], 0.0, 0.0
    for gi, (p, u) in enumerate(store.units):
        if not ercot(p, 2025):
            continue
        pres = store.pres[gi].tolist()
        if not any(pres):
            continue
        loads = store.arr["K"][gi].tolist()
        capk = core.unit_cap(loads, len(loads))
        if capk < core.MIN_CAP_MW:
            continue
        xs = [float(v) if pr else None for v, pr in zip(loads, pres)]
        m = t3.match_unit(xs, sced)
        m.update({"plant_id_eia": p, "plant_name": names.get(p, ""), "unit": u,
                  "fuel": fuel.get((p, u), "UNKNOWN"), "cap_k_mw": capk,
                  "resource_type": agg.types.get(m["resource"], "")})
        cross[(p, u)] = m
        cross_rows.append(m)
        den += capk
        if m["matched"]:
            num += capk
    x1 = num / den if den else None
    cfields = ["plant_id_eia", "plant_name", "unit", "fuel", "cap_k_mw", "pos_hours", "resource", "resource_type",
               "r", "second_resource", "r_other_station", "matched", "reason"]
    write_csv(os.path.join(a.out_dir, "crosswalk.csv"), cfields, cross_rows)
    with open(os.path.join(a.out_dir, "crosswalk_meta.json"), "w", encoding="utf-8") as fh:
        json.dump({"written_utc": dt.datetime.now(t3.UTC).isoformat(), "units": len(cross_rows),
                   "matched": sum(1 for m in cross_rows if m["matched"]), "matched_cap_mw": num,
                   "cap_mw": den, "x1_share": x1, "sced_fossil_resources": len(sced),
                   "k_coverage": coverage.get("K")}, fh, indent=1)
    log("crosswalk written: units", len(cross_rows), "matched", sum(1 for m in cross_rows if m["matched"]),
        "X1 share", x1)

    # ---- SCED stage B: events and controls (chronological)
    days = set()
    for s, e in t3.WINDOWS.values():
        days.update(t3.wanted_op_days(s, e))
    fetch_days(items, days, agg, sdir, index, "events_controls", coverage)

    # ---- trips and labels
    trips, curves, x6 = [], [], {}
    for wname, (s, e) in t3.WINDOWS.items():
        w = wins[wname]
        arr = store.arr[wname]
        curve = [0.0] * (w["we"] - w["ws"])
        for gi, (p, u) in enumerate(store.units):
            if not ercot(p, s.year):
                continue
            loads = arr[gi].tolist()
            if max(loads[max(0, w["ws"] - 3):w["we"]]) <= 0:
                continue
            cap = core.unit_cap(loads, w["we"])
            if cap < core.MIN_CAP_MW:
                continue
            found, contrib = core.detect(loads, w["ws"], w["we"], cap)
            for k, v in enumerate(contrib):
                curve[k] += v
            m = cross.get((p, u))
            for (i, j) in found:
                h = w["h0"] + i
                if m and m["matched"]:
                    mask = agg.mask.get(m["resource"], {})
                    lab = (t3.label(mask, h), t3.label(mask, h, after=1), t3.label(mask, h, after=6))
                    seen = sorted({st for st, bit in (("FAIL", t3.BIT_FAIL), ("OFF", t3.BIT_OFF), ("ON", t3.BIT_ON))
                                   if any(mask.get(x, 0) & bit for x in range(h - 1, h + 3))})
                else:
                    lab, seen = ("UNMATCHED",) * 3, []
                trips.append({"window": wname, "plant_id_eia": p, "plant_name": names.get(p, ""), "unit": u,
                              "fuel": fuel.get((p, u), "UNKNOWN"), "cap_mw": cap, "trip_start_utc": t3.hour_iso(h),
                              "hours_off": "" if j is None else j - i,
                              "resource": m["resource"] if m and m["matched"] else "",
                              "resource_type": agg.types.get(m["resource"], "") if m and m["matched"] else "",
                              "r": m["r"] if m and m["matched"] else "", "label": lab[0], "label_1h": lab[1],
                              "label_6h": lab[2], "status_bits_seen": "|".join(seen)})
        hourly_out = {}
        for k in range(len(curve)):
            h = w["h0"] + w["ws"] + k
            hourly_out[h] = agg.fossil_out_mean(h)
            curves.append({"window": wname, "hour_utc": t3.hour_iso(h), "cems_trip_mw": round(curve[k], 1),
                           "fossil_out_hsl_mw": "" if hourly_out[h] is None else round(hourly_out[h], 1)})
        if wname in t3.EVENTS:
            hs = sorted(hourly_out)
            r, n = t3.pearson([curve[h - hs[0]] for h in hs], [hourly_out[h] for h in hs])
            x6[wname] = r
            w["peak_days"] = t3.peak_days(hourly_out)
        log(wname, "trips", sum(1 for t in trips if t["window"] == wname))

    def labels(names_, key="label", pred=None):
        return [t[key] for t in trips if t["window"] in names_ and (pred is None or pred(t))]

    peak = {wn: set(wins[wn]["peak_days"]) for wn in t3.EVENTS}
    peak_labels = labels(t3.EVENTS, pred=lambda t: dt.date.fromisoformat(t["trip_start_utc"][:10]) in peak[t["window"]])
    scores = t3.score(x1, labels(t3.EVENTS), labels(t3.CONTROLS), peak_labels, x6)
    brier, nb = t3.brier(scores)

    counts = {}
    for wn in t3.WINDOWS:
        c = collections.Counter(t["label"] for t in trips if t["window"] == wn)
        capc = collections.Counter()
        for t in trips:
            if t["window"] == wn:
                capc[t["label"]] += t["cap_mw"]
        f, fa, sh = t3.f_share(labels((wn,)))
        f1 = t3.f_share(labels((wn,), "label_1h"))[0]
        f6 = t3.f_share(labels((wn,), "label_6h"))[0]
        by_fuel = {}
        for fu in sorted({t["fuel"] for t in trips if t["window"] == wn}):
            by_fuel[fu] = t3.f_share(labels((wn,), pred=lambda t, fu=fu: t["fuel"] == fu))
        counts[wn] = {"labels": dict(c), "cap_mw_by_label": dict(capc), "F": f, "fail": fa, "shut": sh,
                      "F_1h": f1, "F_6h": f6, "F_by_fuel": by_fuel}

    # ---- E2026 unit-level status table (all fuels; ungraded)
    tfields = ["resource", "type", "out_utc", "from_status", "to_status", "hsl_before_mw", "back_utc", "back_status"]
    write_csv(os.path.join(a.out_dir, "e2026_status_transitions.csv"), tfields, agg.transitions)
    types = sorted({t for (t, _) in agg.type_out})
    rows = []
    for h in range(tr[0], tr[1]):
        row = {"hour_utc": t3.hour_iso(h)}
        for ty in types:
            v = agg.type_out_mean(ty, h)
            row[ty] = "" if v is None else round(v, 1)
        rows.append(row)
    write_csv(os.path.join(a.out_dir, "e2026_out_capacity_by_type.csv"), ["hour_utc"] + types, rows)
    tr_by_type = collections.Counter(t["type"] for t in agg.transitions)
    tr_mw_by_type = collections.Counter()
    for t in agg.transitions:
        tr_mw_by_type[t["type"]] += t["hsl_before_mw"] or 0.0

    tf = ["window", "plant_id_eia", "plant_name", "unit", "fuel", "cap_mw", "trip_start_utc", "hours_off", "resource",
          "resource_type", "r", "label", "label_1h", "label_6h", "status_bits_seen"]
    write_csv(os.path.join(a.out_dir, "truth3_trips.csv"), tf, trips)
    write_csv(os.path.join(a.out_dir, "truth3_curves.csv"),
              ["window", "hour_utc", "cems_trip_mw", "fossil_out_hsl_mw"], curves)

    out = {"preregistration": "truth-3", "plan": "docs/truth3-plan.md", "started_utc": started,
           "finished_utc": dt.datetime.now(t3.UTC).isoformat(), "outage_source_commit": COMMIT,
           "outage_source_sha256": shas, "execution_choices": EXECUTION_CHOICES,
           "sced_coverage": coverage, "crosswalk": {"units": len(cross_rows),
                                                    "matched": sum(1 for m in cross_rows if m["matched"]),
                                                    "x1_share": x1},
           "peak_days": {wn: [x.isoformat() for x in wins[wn]["peak_days"]] for wn in t3.EVENTS},
           "x6_r": x6, "predictions": scores, "brier": brier, "brier_n": nb, "coin_brier": 0.25,
           "windows": counts, "e2026_transitions_by_type": dict(tr_by_type),
           "e2026_transition_mw_by_type": dict(tr_mw_by_type)}
    with open(os.path.join(a.out_dir, "truth3.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, default=str)

    word = {True: "held", False: "failed", None: "not scorable"}
    lines = ["# truth-3 results (machine-written)", "",
             "Crosswalk: %d ERCOT CEMS units, %d matched, X1 share %s." % (
                 len(cross_rows), sum(1 for m in cross_rows if m["matched"]), x1), "",
             "| window | FAIL | SHUT | OTHER | UNMATCHED | F | F 1h | F 6h |", "|---|---|---|---|---|---|---|---|"]
    for wn in t3.WINDOWS:
        c = counts[wn]
        lines.append("| %s | %d | %d | %d | %d | %s | %s | %s |" % (
            wn, c["labels"].get("FAIL", 0), c["labels"].get("SHUT", 0), c["labels"].get("OTHER", 0),
            c["labels"].get("UNMATCHED", 0), c["F"], c["F_1h"], c["F_6h"]))
    lines += ["", "| id | value | n | stated P | result |", "|---|---|---|---|---|"]
    for k, v in scores.items():
        lines.append("| %s | %s | %s | %.2f | %s |" % (k, v.get("value"), v.get("n", ""), v["p_stated"],
                                                      word[v["held"]]))
    lines += ["", "Brier %s over %d scorable (coin 0.25)." % (brier, nb),
              "SCED coverage: %s" % json.dumps({k: v for k, v in coverage.items() if k != "errors"}),
              "E2026 ON->OUT/EMRSWGR transitions by type: %s" % dict(tr_by_type)]
    with open(os.path.join(a.out_dir, "truth3.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
