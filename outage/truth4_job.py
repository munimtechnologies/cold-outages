# SPDX-License-Identifier: Apache-2.0
"""truth-4 job: unit-level failure rates of every ERCOT thermal resource over the whole public
60-Day SCED Disclosure archive (NP3-965-ER), graded once against docs/truth4-plan.md
(Pre-registration id: truth-4).

Order (as pre-registered):
 0. tests (also run by the job runner before this script);
 1. snapshot ERCOT's rolling Unplanned Resource Outages Report (NP1-346-ER, kept 31 days on
    ERCOT's page) into the data volume as raw zips: no parsing, kept for the later validation
    step truth-4b;
 2. wait until the plan is public on main;
 3. read every SCED operating day in time order (cached compact files from truth-3 and from
    earlier truth-4 attempts are reused), run the status rules of truth4_core, write the tables
    and grade Q1-Q9 once.

Run history: truth4-v1 (2026-12-28) was stopped from outside at operating day 425 of 1,009 when
the host's Linux VM went down; it wrote no results. truth4-v2 runs the same rules and resumes
from the same day cache. The only change is robustness of that cache: the index is written
atomically and, if unreadable, rebuilt from the cached file names.

Data, all public without login: ERCOT 60-Day SCED Disclosure Reports and NP1-346-ER.
MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.

    python truth4_job.py --data-dir DATA --out-dir OUT [--wait-for URL --token TEXT --minutes N]
"""
import argparse
import csv
import datetime as dt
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
import sced_parse as t3  # noqa: E402  (SCED parsing, copied unchanged from truth3_core)
import truth4_core as t4  # noqa: E402

LISTING_URL = "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=%d"
DOWNLOAD_URL = "https://www.ercot.com/misdownload/servlets/mirDownload?doclookupId=%s"
SCED_RTID = 13052
NP1_RTID = 22912
UA = {"User-Agent": "mv2-cold-outages-truth4/1.0 (MV2 of Munim, Inc.; mv2@munimtech.com)"}
PLAN_URL = "https://raw.githubusercontent.com/munimtechnologies/cold-outages/main/docs/truth4-plan.md"
PLAN_TOKEN = "Pre-registration id: truth-4."
NAMES_URL = "https://raw.githubusercontent.com/munimtechnologies/cold-outages/main/data/truth3-v2/crosswalk.csv"

EXECUTION_CHOICES = [
    "Operating days: every date from the earliest to the latest 'publish date minus 60 days' in the listing.",
    "For each day the regular posting is tried first, then supplemental ones, then postings of the two "
    "neighbouring guessed days; the operating day used is the one written in the file.",
    "Days are fed strictly in date order; a missing day breaks continuity (gaps over 60 min are never events).",
    "Plant names come from truth-3's published crosswalk (matched units, capacity-weighted vote per station "
    "code); stations without a match keep only ERCOT's code.",
    "truth4-v1 was stopped from outside at day 425 of 1,009 with no results; truth4-v2 re-reads every day "
    "from the start, using the day files v1 had already cached (same rules, same parsing).",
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


def parse_listing(obj):
    out = []
    for entry in (obj or {}).get("ListDocsByRptTypeRes", {}).get("DocumentList", []) or []:
        doc = (entry or {}).get("Document") or {}
        name = str(doc.get("ConstructedName", ""))
        doc_id = str(doc.get("DocID", ""))
        publish = str(doc.get("PublishDate", ""))
        if not doc_id.isdigit() or len(publish) < 10 or not name.endswith(".zip"):
            continue
        try:
            dt.date.fromisoformat(publish[:10])
        except ValueError:
            continue
        out.append({"name": name, "doc_id": doc_id, "publish": publish})
    return out


def list_postings(rtid):
    return parse_listing(json.loads(http_get(LISTING_URL % rtid).decode("utf-8")))


# ---------------------------------------------------------------- step 1: NP1-346-ER snapshot

def archive_np1(ddir):
    os.makedirs(ddir, exist_ok=True)
    man = os.path.join(ddir, "manifest.jsonl")
    have = set()
    if os.path.exists(man):
        with open(man, encoding="utf-8") as f:
            for line in f:
                try:
                    have.add(json.loads(line)["doc_id"])
                except (ValueError, KeyError):
                    pass
    items = list_postings(NP1_RTID)
    new = 0
    for it in sorted(items, key=lambda x: x["publish"]):
        if it["doc_id"] in have:
            continue
        try:
            data = http_get(DOWNLOAD_URL % it["doc_id"], timeout=300)
        except Exception as e:  # noqa: BLE001
            log("NP1-346-ER download failed", it["name"], e)
            continue
        if data[:2] != b"PK":
            log("NP1-346-ER not a zip", it["name"])
            continue
        with open(os.path.join(ddir, it["name"]), "wb") as f:
            f.write(data)
        members = zipfile.ZipFile(io.BytesIO(data)).namelist()
        rec = dict(it, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), members=members,
                   saved_utc=dt.datetime.now(t4.UTC).isoformat())
        with open(man, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        have.add(it["doc_id"])
        new += 1
        time.sleep(2)
    log("NP1-346-ER: listed", len(items), "new", new, "archived total", len(have))
    return {"listed": len(items), "new": new, "archived_total": len(have),
            "oldest_listed": min((i["publish"] for i in items), default=None),
            "newest_listed": max((i["publish"] for i in items), default=None)}


# ---------------------------------------------------------------- step 3: SCED days

def is_supplemental(name):
    return "SUPPLEMENTAL" in name.upper()


def by_guess_day(items):
    out = {}
    for it in items:
        out.setdefault(t3.guess_op_day(it["publish"]), []).append(it)
    return out


def candidates(by_guess, day):
    """Postings to try for an operating day: the day's own guess (regular before supplemental,
    newest first), then the neighbouring guesses in the same order."""
    def newest_first(lst):
        reg = sorted([x for x in lst if not is_supplemental(x["name"])], key=lambda x: x["publish"], reverse=True)
        sup = sorted([x for x in lst if is_supplemental(x["name"])], key=lambda x: x["publish"], reverse=True)
        return reg + sup

    one = dt.timedelta(days=1)
    return newest_first(by_guess.get(day, [])) + newest_first(by_guess.get(day - one, []) + by_guess.get(day + one, []))


def all_days(by_guess):
    if not by_guess:
        return []
    a, b = min(by_guess), max(by_guess)
    out = []
    while a <= b:
        out.append(a)
        a += dt.timedelta(days=1)
    return out


def seed_day_files(index):
    """{operating day: compact file name} from the cache index (names gen-<day>-<docid>.csv.gz)."""
    out = {}
    for fname in index.values():
        parts = fname.split("-")
        if len(parts) >= 5 and parts[0] == "gen":
            try:
                out.setdefault(dt.date(int(parts[1]), int(parts[2]), int(parts[3])), fname)
            except ValueError:
                pass
    return out


def doc_id_of(fname):
    """'gen-2025-10-01-123.csv.gz' or 'gen-unknown-123.csv.gz' -> '123'; anything else -> None."""
    if not (fname.startswith("gen-") and fname.endswith(".csv.gz")):
        return None
    tail = fname[:-len(".csv.gz")].rsplit("-", 1)[-1]
    return tail if tail.isdigit() else None


def load_index(sdir):
    """{doc id: cached file name}. Reads index.json if it parses, adds any cached day file it
    lacks (a run stopped between writing a day file and the index), drops entries whose file is
    gone. Returns (index, note)."""
    ipath = os.path.join(sdir, "index.json")
    index, note = {}, "no index"
    if os.path.exists(ipath):
        try:
            with open(ipath, encoding="utf-8") as f:
                got = json.load(f)
            index = {str(k): str(v) for k, v in got.items()} if isinstance(got, dict) else {}
            note = "index read"
        except (ValueError, OSError) as e:
            note = "index unreadable (%s); rebuilt from file names" % type(e).__name__
    present = set(os.listdir(sdir)) if os.path.isdir(sdir) else set()
    dropped = [k for k, v in index.items() if v not in present]
    for k in dropped:
        del index[k]
    added = 0
    for fname in sorted(present):
        d = doc_id_of(fname)
        if d is not None and d not in index:
            index[d] = fname
            added += 1
    return index, "%s; %d entries, %d added from files, %d dropped" % (note, len(index), added, len(dropped))


def save_index(sdir, index):
    ipath = os.path.join(sdir, "index.json")
    tmp = ipath + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(index, f, indent=0, sort_keys=True)
    os.replace(tmp, ipath)


def read_compact(path):
    import gzip
    rows = []
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        for r in csv.reader(f):
            rows.append((int(r[0]), r[1], r[2], r[3], t3.to_float(r[4]), t3.to_float(r[5]), r[6]))
    return rows


def write_compact(path, rows):
    import gzip
    tmp = path + ".part"
    with gzip.open(tmp, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        for e, res, typ, st, hsl, out, day in rows:
            w.writerow([e, res, typ, st, "" if hsl is None else hsl, "" if out is None else out, day])
    os.replace(tmp, path)


def op_day_of(rows):
    counts = {}
    for r in rows:
        counts[r[6]] = counts.get(r[6], 0) + 1
    if not counts:
        return None
    best = max(sorted(counts), key=lambda k: counts[k])
    return dt.datetime.strptime(best, "%m/%d/%Y").date()


def gen_member(zf):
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


def fetch_posting(item, sdir, index):
    data = http_get(DOWNLOAD_URL % item["doc_id"], timeout=900)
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
    save_index(sdir, index)
    time.sleep(1)
    return day, fname, rows


def load_names():
    """{station code: EIA plant name} from truth-3's crosswalk on main, if it is there."""
    try:
        text = http_get(NAMES_URL, timeout=60, tries=2).decode("utf-8")
    except Exception as e:  # noqa: BLE001
        log("names unavailable:", e)
        return {}
    return names_from_crosswalk(text.splitlines())


def names_from_crosswalk(lines):
    votes = {}
    for r in csv.DictReader(lines):
        if str(r.get("matched", "")).strip() != "True" or not r.get("resource"):
            continue
        st = t4.station(r["resource"])
        v = votes.setdefault(st, {})
        v[r.get("plant_name", "")] = v.get(r.get("plant_name", ""), 0.0) + (t3.to_float(r.get("cap_k_mw")) or 0.0)
    return {st: max(sorted(v), key=lambda k: v[k]) for st, v in votes.items() if v}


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
    ap.add_argument("--minutes", type=int, default=480)
    a = ap.parse_args()
    os.makedirs(a.data_dir, exist_ok=True)
    os.makedirs(a.out_dir, exist_ok=True)
    started = dt.datetime.now(t4.UTC).isoformat()
    import unittest
    res = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.discover(HERE, pattern="test_*.py"))
    if not res.wasSuccessful():
        log("tests failed; no data is read")
        sys.exit(2)

    try:
        np1 = archive_np1(os.path.join(a.data_dir, "np1-346-er"))
    except Exception as e:  # noqa: BLE001
        log("NP1-346-ER archive failed:", e)
        np1 = {"error": str(e)[:300]}
    with open(os.path.join(a.out_dir, "np1_archive.json"), "w", encoding="utf-8") as fh:
        json.dump(np1, fh, indent=1)

    if a.wait_for and not wait_for(a.wait_for, a.token, a.minutes):
        sys.exit(3)

    sdir = os.path.join(a.data_dir, "sced")
    os.makedirs(sdir, exist_ok=True)
    index, index_note = load_index(sdir)
    log("cache:", index_note)
    day_files = seed_day_files(index)
    items = list_postings(SCED_RTID)
    bg = by_guess_day(items)
    days = all_days(bg)
    log("SCED postings", len(items), "operating days", len(days), days[0] if days else None,
        days[-1] if days else None, "cached days", len(day_files))
    tried = set()
    fed, missing, errors, late = [], [], [], []
    fleet = t4.Fleet()
    for day in days:
        rows = None
        if day in day_files and os.path.exists(os.path.join(sdir, day_files[day])):
            rows = read_compact(os.path.join(sdir, day_files[day]))
        else:
            for it in candidates(bg, day):
                if it["doc_id"] in tried or it["doc_id"] in index:
                    continue
                tried.add(it["doc_id"])
                try:
                    got_day, fname, got_rows = fetch_posting(it, sdir, index)
                except Exception as e:  # noqa: BLE001
                    errors.append({"day": day.isoformat(), "posting": it["name"], "error": str(e)[:300]})
                    continue
                if got_day is not None:
                    day_files.setdefault(got_day, fname)
                if got_day == day:
                    rows = got_rows
                    if t3.guess_op_day(it["publish"]) != day:
                        late.append(day.isoformat())
                    break
        if rows is None:
            missing.append(day.isoformat())
            log("day", day, "MISSING")
            continue
        fleet.feed_day(rows)
        fed.append(day.isoformat())
        if len(fed) % 25 == 0:
            log("fed", len(fed), "of", len(days), "last", day, "units", len(fleet.units))
    sums = fleet.finish()
    coverage = len(fed) / len(days) if days else None
    names = load_names()
    for s in sums:
        s["plant_name"] = names.get(s["station"], "")

    scores = t4.score(sums, coverage)
    brier, nb = t4.brier(scores)

    ufields = ["unit", "station", "plant_name", "type", "group", "configs", "max_hsl_mw", "eligible",
               "flag_out_as_off", "service_h", "out_h", "starts", "leaves", "gap_skips", "ut_events", "hot_events",
               "emrsw_events", "rate_per_1000h", "ut_per_100_starts", "foh_capped_h", "efor_like", "median_out_h",
               "censored_events", "service_h_H1", "service_h_H2", "ut_H1", "ut_H2", "service_h_DJF", "ut_DJF",
               "service_h_JJA", "ut_JJA", "service_h_OTH", "ut_OTH"]
    write_csv(os.path.join(a.out_dir, "truth4_units.csv"), ufields, sums)
    prow = t4.plants(sums, names)
    write_csv(os.path.join(a.out_dir, "truth4_plants.csv"),
              ["station", "plant_name", "groups", "units", "units_rated", "flagged_units", "max_hsl_mw",
               "service_h", "ut_events", "hot_events", "rate_per_1000h", "foh_capped_h"], prow)
    evrows = []
    for k in sorted(fleet.units):
        u = fleet.units[k]
        for ev in u.events:
            iso = lambda x: "" if x is None else dt.datetime.fromtimestamp(x, tz=t4.UTC).isoformat()  # noqa: E731
            evrows.append({"unit": k, "group": u.group, "last_online_utc": iso(ev["t0"]), "out_utc": iso(ev["out_e"]),
                           "hsl_before_mw": ev["hsl0"], "output_before_mw": ev["out0"], "hot": ev["hot"],
                           "via_emrsw": ev["via_emrsw"], "back_utc": iso(ev["back_e"]),
                           "out_h": "" if ev["back_e"] is None else round((ev["back_e"] - ev["out_e"]) / 3600.0, 2)})
    write_csv(os.path.join(a.out_dir, "truth4_events.csv"),
              ["unit", "group", "last_online_utc", "out_utc", "hsl_before_mw", "output_before_mw", "hot",
               "via_emrsw", "back_utc", "out_h"], evrows)
    groups = {}
    for s in sums:
        if not s["eligible"] or s["flag_out_as_off"]:
            continue
        g = groups.setdefault(s["group"], {"group": s["group"], "units": 0, "service_h": 0.0, "ut_events": 0,
                                           "hot_events": 0, "starts": 0, "foh_capped_h": 0.0})
        g["units"] += 1
        for f in ("service_h", "ut_events", "hot_events", "starts", "foh_capped_h"):
            g[f] += s[f]
    for g in groups.values():
        g["rate_per_1000h"] = round(1000.0 * g["ut_events"] / g["service_h"], 4) if g["service_h"] else None
        g["ut_per_100_starts"] = round(100.0 * g["ut_events"] / g["starts"], 4) if g["starts"] else None
        g["service_h"] = round(g["service_h"], 1)
        g["foh_capped_h"] = round(g["foh_capped_h"], 1)
    write_csv(os.path.join(a.out_dir, "truth4_groups.csv"),
              ["group", "units", "service_h", "ut_events", "hot_events", "starts", "rate_per_1000h",
               "ut_per_100_starts", "foh_capped_h"], [groups[k] for k in sorted(groups)])

    out = {"preregistration": "truth-4", "plan": "docs/truth4-plan.md", "started_utc": started,
           "finished_utc": dt.datetime.now(t4.UTC).isoformat(), "execution_choices": EXECUTION_CHOICES,
           "np1_346_er_archive": np1, "cache": index_note,
           "sced": {"postings_listed": len(items), "days_wanted": len(days),
                    "first_day": days[0].isoformat() if days else None,
                    "last_day": days[-1].isoformat() if days else None, "days_fed": len(fed),
                    "coverage": coverage, "missing": missing, "fed_from_neighbour_posting": late,
                    "errors": errors[:200], "error_count": len(errors)},
           "units": len(sums), "eligible": sum(1 for s in sums if s["eligible"]),
           "flagged_eligible": sum(1 for s in sums if s["eligible"] and s["flag_out_as_off"]),
           "names_matched_stations": len(names), "groups": groups,
           "predictions": scores, "brier": brier, "brier_n": nb, "coin_brier": 0.25}
    with open(os.path.join(a.out_dir, "truth4.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, default=str)
    word = {True: "held", False: "failed", None: "not scorable"}
    lines = ["# truth-4 results (machine-written)", "",
             "SCED days fed %d of %d (%s to %s); units %d, eligible %d, flagged %d." % (
                 len(fed), len(days), out["sced"]["first_day"], out["sced"]["last_day"], len(sums),
                 out["eligible"], out["flagged_eligible"]), "",
             "| id | value | n | stated P | result |", "|---|---|---|---|---|"]
    for q, v in scores.items():
        lines.append("| %s | %s | %s | %.2f | %s |" % (q, v.get("value"), v.get("n", ""), v["p_stated"], word[v["held"]]))
    lines += ["", "Brier %s over %d scorable (coin 0.25)." % (brier, nb)]
    with open(os.path.join(a.out_dir, "truth4.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
