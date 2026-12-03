# SPDX-License-Identifier: Apache-2.0
"""truth-2 core: check fossil-unit trips found in EPA's public hourly data (the
outage-1 rule, unchanged) against ERCOT's daily, unit-level Unplanned Resource
Outages Report (NP1-346-ER) for Winter Storm Elliott (E2022), the January 2025
arctic events (E2025) and Winter 2026 (E2026).

Pure Python (standard library only). Written 2026-12-03, before any NP1-346-ER
file and any CEMS hour of these events was read. The plan, with every
definition and prediction, is docs/truth2-plan.md (Pre-registration id:
truth-2), including its dated note of 2026-12-03 on the report's format.

Trips come from the job (outage-1's outage_core), one dict per trip:
  {"unit": str, "start_utc": aware datetime, "cap": MW, "fclass": "gas" |
   "coal" | "oil" | "other"}
Records come from load_snapshot() on each daily zip.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's
name. Apache-2.0.
"""
import datetime as dt
import io
import math
import re
import zipfile
import xml.etree.ElementTree as ET

UTC = dt.timezone.utc
TOL_H = 3.0                      # |record start - trip start| allowed, hours
RATIO_LO, RATIO_HI = 0.25, 4.0   # record MW reduction / CEMS capability
FULL_FRAC = 0.02                 # full outage: available <= 2% of maximum
MIN_MW = 25.0                    # smallest record (recall) and trip size
LARGE_MW = 100.0                 # "large" trip for the unmatched share
LARGE_TOL_H = 24.0               # time tolerance for the unmatched share
FOSSIL = ("gas", "coal", "oil")
LOOKBACK_CHANGE = dt.date(2023, 1, 27)   # ERCOT notice M-C012723-01
SNAP_MIN, SNAP_MAX = dt.date(2022, 12, 11), dt.date(2026, 12, 1)
MIN_TRIPS_W1, MIN_ELIG_W3, MIN_LARGE_W5 = 30, 20, 10
W1_BAR, W2_FACTOR, W3_BAR, W4_BAR = 0.60, 2.0, 0.40, 0.70


def _z(y, m, d):
    return dt.datetime(y, m, d, tzinfo=UTC)


# outage-1 event windows, UTC, end exclusive (docs/ground-truth-sources.md)
EVENTS = {
    "E2011": (_z(2011, 2, 1), _z(2011, 2, 6)),
    "E2014": (_z(2014, 1, 5), _z(2014, 1, 9)),
    "E2018": (_z(2018, 1, 15), _z(2018, 1, 18)),
    "E2021": (_z(2021, 2, 8), _z(2021, 2, 21)),
    "E2022": (_z(2022, 12, 21), _z(2022, 12, 27)),
    "E2025": (_z(2025, 1, 3), _z(2025, 1, 25)),
    "E2026": (_z(2026, 1, 22), _z(2026, 2, 3)),
}
TRUTH2_EVENTS = ("E2022", "E2025", "E2026")
HEATHER = (_z(2024, 1, 12), _z(2024, 1, 20))   # 2024-01-12 to 2024-01-19 inclusive
CONTROL_SHIFTS_D = (-364, 364, -728, -1092, 728)

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


# ---------------------------------------------------------------- xlsx reading
def col_index(ref):
    """'A1' -> 0, 'C7' -> 2, 'AA3' -> 26."""
    m = re.match(r"([A-Z]+)", ref or "")
    if not m:
        return None
    n = 0
    for ch in m.group(1):
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def read_xlsx(data):
    """xlsx bytes -> ([(sheet name, rows)], date1904). rows: lists of cell
    values (str, float or None), one list per <row> element."""
    z = zipfile.ZipFile(io.BytesIO(data))
    names = set(z.namelist())
    shared = []
    if "xl/sharedStrings.xml" in names:
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in root.iter(NS + "si"):
            shared.append("".join(t.text or "" for t in si.iter(NS + "t")))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    pr = wb.find(NS + "workbookPr")
    d1904 = pr is not None and str(pr.get("date1904", "")).lower() in ("1", "true")
    rels = {}
    if "xl/_rels/workbook.xml.rels" in names:
        for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")):
            rels[r.get("Id")] = r.get("Target") or ""
    sheets = []
    sh_el = wb.find(NS + "sheets")
    for i, s in enumerate(list(sh_el) if sh_el is not None else []):
        tgt = (rels.get(s.get(RNS + "id")) or "worksheets/sheet%d.xml" % (i + 1)).lstrip("/")
        path = tgt if tgt.startswith("xl/") else "xl/" + tgt
        if path in names:
            sheets.append((s.get("name") or "sheet%d" % (i + 1), path))
    out = []
    for name, path in sheets:
        root = ET.fromstring(z.read(path))
        rows = []
        for row in root.iter(NS + "row"):
            vals = {}
            for c in row.findall(NS + "c"):
                t = c.get("t")
                v = c.find(NS + "v")
                if t == "s" and v is not None and v.text is not None:
                    val = shared[int(v.text)]
                elif t == "inlineStr":
                    isel = c.find(NS + "is")
                    val = "".join(x.text or "" for x in isel.iter(NS + "t")) if isel is not None else None
                elif v is None or v.text is None:
                    val = None
                elif t in ("str", "e", "b"):
                    val = v.text
                else:
                    try:
                        val = float(v.text)
                    except ValueError:
                        val = v.text
                ci = col_index(c.get("r"))
                vals[len(vals) if ci is None else ci] = val
            rows.append([vals.get(k) for k in range(max(vals) + 1)] if vals else [])
        out.append((name, rows))
    return out, d1904


def xlsx_members(data, name=""):
    """Daily zip (possibly nested) or a bare xlsx -> [(member name, xlsx bytes)]."""
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    if "xl/workbook.xml" in names:
        return [(name, data)]
    out = []
    for n in sorted(names):
        low = n.lower()
        if low.endswith(".xlsx"):
            out.append((n, z.read(n)))
        elif low.endswith(".zip"):
            out.extend(xlsx_members(z.read(n), n))
    return out


# ---------------------------------------------------------------- cells
def norm_text(x):
    return re.sub(r"\s+", " ", "" if x is None else str(x)).strip().upper()


def to_num(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def excel_serial(x, d1904=False):
    base = dt.datetime(1904, 1, 1) if d1904 else dt.datetime(1899, 12, 30)
    minutes = int(round(float(x) * 1440.0))
    return base + dt.timedelta(minutes=minutes)


TIME_FORMATS = ("%m/%d/%Y %H:%M", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %I:%M %p", "%m/%d/%Y %I:%M:%S %p",
                "%m/%d/%y %H:%M", "%m/%d/%y %H:%M:%S", "%m/%d/%y %I:%M %p", "%m/%d/%y %I:%M:%S %p",
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M",
                "%m/%d/%Y")


def parse_local(x, d1904=False):
    """Cell -> naive Central-prevailing-time datetime, or None."""
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return excel_serial(x, d1904) if 30000 < x < 60000 else None
    s = re.sub(r"\s+", " ", str(x)).strip()
    if not s:
        return None
    try:
        f = float(s)
        return excel_serial(f, d1904) if 30000 < f < 60000 else None
    except ValueError:
        pass
    for fmt in TIME_FORMATS:
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _nth_sunday(year, month, n):
    d = dt.date(year, month, 1)
    d += dt.timedelta(days=(6 - d.weekday()) % 7)
    return d + dt.timedelta(weeks=n - 1)


def central_offset_h(local):
    """Hours to add to US Central prevailing local time to get UTC: 5 in
    daylight time, 6 in standard time (US rules since 2007). The repeated
    hour at fall-back is read as daylight time, as gridstatus does; the
    skipped hour at spring-forward as standard time."""
    y = local.year
    on = dt.datetime.combine(_nth_sunday(y, 3, 2), dt.time(3))
    off = dt.datetime.combine(_nth_sunday(y, 11, 1), dt.time(2))
    return 5 if on <= local < off else 6


def local_to_utc(local):
    if local is None:
        return None
    return (local + dt.timedelta(hours=central_offset_h(local))).replace(tzinfo=UTC)


# ---------------------------------------------------------------- classes
COAL_CODES = frozenset({"coa", "lig", "cllig", "sub", "subbit", "bit"})
GAS_CODES = frozenset({"ng", "cc", "ccgt", "ccle", "scgt", "scle", "gsreh", "gsnonr", "gssup", "gt", "ct"})
OIL_CODES = frozenset({"dfo", "rfo", "fo"})
FORCED_CODES = frozenset({"fr", "fe", "frcd"})


def fuel_class(x):
    """Fuel Type text -> "gas", "coal", "oil" or None (not fossil / unknown).
    Plan rules first (substrings), then ERCOT resource-category codes."""
    s = "" if x is None else str(x).lower()
    if not s.strip():
        return None
    if "coal" in s or "lignite" in s:
        return "coal"
    if "gas" in s or "combined cycle" in s:
        return "gas"
    if "oil" in s or "diesel" in s:
        return "oil"
    toks = set(re.findall(r"[a-z]+", s))
    if toks & COAL_CODES:
        return "coal"
    if toks & GAS_CODES:
        return "gas"
    if toks & OIL_CODES:
        return "oil"
    return None


def is_forced(x):
    s = "" if x is None else str(x).lower()
    return "forced" in s or bool(set(re.findall(r"[a-z]+", s)) & FORCED_CODES)


# ---------------------------------------------------------------- header and records
def _key(x):
    return re.sub(r"[^a-z0-9]", "", "" if x is None else str(x).lower())


def header_field(cell):
    k = _key(cell)
    if not k:
        return None
    if "reduction" in k:
        return "mw_red"
    if "during" in k:
        return "mw_avail"
    if "maximum" in k or k.endswith("max") or "mwmax" in k:
        return "mw_max"
    if "start" in k:
        return "start"
    if "plannedend" in k:
        return "planned_end"
    if "actualend" in k:
        return "actual_end"
    if "returntoservice" in k:
        return "rts"
    if "unitcode" in k or k == "resourcecode":
        return "unit_code"
    if "fuel" in k:
        return "fuel"
    if "outagetype" in k:
        return "otype"
    if "nature" in k:
        return "work"
    if k in ("resourcename", "name"):
        return "name"
    return None


def map_header(row):
    """Header row -> {field: column}. First matching column wins."""
    m = {}
    for i, cell in enumerate(row):
        f = header_field(cell)
        if f and f not in m:
            m[f] = i
    return m


def header_ok(m):
    return ("start" in m and ("unit_code" in m or "name" in m) and "fuel" in m
            and ("mw_red" in m or ("mw_max" in m and "mw_avail" in m)))


def find_header(rows):
    for i, row in enumerate(rows[:40]):
        m = map_header(row)
        if header_ok(m):
            return i, m
    return None, {}


def make_record(row, m, d1904=False):
    def get(f):
        i = m.get(f)
        return row[i] if (i is not None and i < len(row)) else None
    start = parse_local(get("start"), d1904)
    unit = norm_text(get("unit_code")) or norm_text(get("name"))
    if start is None or not unit:
        return None
    mx, av, red = to_num(get("mw_max")), to_num(get("mw_avail")), to_num(get("mw_red"))
    if red is None and mx is not None and av is not None:
        red = mx - av
    end = (parse_local(get("actual_end"), d1904) or parse_local(get("planned_end"), d1904)
           or parse_local(get("rts"), d1904))
    fuel, otype = norm_text(get("fuel")), norm_text(get("otype"))
    return {"unit": unit, "name": norm_text(get("name")), "fuel": fuel, "fclass": fuel_class(fuel),
            "otype": otype, "forced": is_forced(otype), "mw_max": mx, "mw_avail": av, "mw_red": red,
            "start_utc": local_to_utc(start), "end_utc": local_to_utc(end), "work": norm_text(get("work"))}


def parse_sheets(sheets, d1904=False):
    """Sheets from read_xlsx -> (records, info), from every sheet with a recognised header."""
    recs, info = [], {"sheets": []}
    for name, rows in sheets:
        hi, m = find_header(rows)
        entry = {"sheet": name, "rows": len(rows), "header_row": hi}
        info["sheets"].append(entry)
        if hi is None:
            continue
        first = next((x for x in rows[hi] if norm_text(x)), "")
        entry["header"] = [None if x is None else str(x) for x in rows[hi]]
        entry["map"] = m
        entry["starts_with_resource_name"] = norm_text(first).startswith("RESOURCE NAME")
        n0 = len(recs)
        for k in range(hi + 1, len(rows)):
            r = make_record(rows[k], m, d1904)
            if r is not None:
                r["sheet"], r["row"] = name, k
                recs.append(r)
        entry["records"] = len(recs) - n0
    info["records"] = len(recs)
    return recs, info


_DATE_RES = (re.compile(r"_(20\d{6})\.xlsx$", re.I), re.compile(r"\.(20\d{6})\.\d+\."),
             re.compile(r"(?<!\d)(20\d{6})(?!\d)"))


def posting_date(*names):
    """Posting date from the xlsx or zip file name, e.g. UnplannedResOutage_20221226.xlsx
    or rpt.00022912.0000000000000000.20261202.050059247.UnplannedResOutage.zip."""
    for n in names:
        if not n:
            continue
        s = str(n).replace("\\", "/").rsplit("/", 1)[-1]
        for rx in _DATE_RES:
            mt = rx.search(s)
            if mt:
                try:
                    return dt.datetime.strptime(mt.group(1), "%Y%m%d").date()
                except ValueError:
                    pass
    return None


def snapshot_day(posted):
    """Operating day a posting describes: 4 days back before 2023-01-27, 3 days from then on
    (ERCOT market notice M-C012723-01)."""
    return posted - dt.timedelta(days=4 if posted < LOOKBACK_CHANGE else 3)


def load_snapshot(data, name=""):
    """One daily zip (or bare xlsx) -> (records, [info per xlsx])."""
    recs, infos = [], []
    for member, xb in xlsx_members(data, name):
        posted = posting_date(member, name)
        snap = snapshot_day(posted) if posted else None
        sheets, d1904 = read_xlsx(xb)
        rs, info = parse_sheets(sheets, d1904)
        for r in rs:
            r["posted"], r["snap_day"] = posted, snap
        recs.extend(rs)
        info.update({"file": name, "member": member, "posted": posted.isoformat() if posted else None,
                     "snap_day": snap.isoformat() if snap else None})
        infos.append(info)
    return recs, infos


def snapshot_days(window):
    """First and last snapshot day used for a window (one day before to three after)."""
    return (window[0] - dt.timedelta(days=1)).date(), (window[1] + dt.timedelta(days=3)).date()


def select_and_dedupe(recs, window):
    """Records of the window's snapshots, deduplicated on (unit, start); each key keeps the
    row of its latest snapshot and counts the snapshots it appeared in. Rows of old-format
    postings that had already ended before the window's first snapshot day are dropped
    (this cannot change any score: such a record starts > 24 h before the window)."""
    lo, hi = snapshot_days(window)
    cut = window[0] - dt.timedelta(days=1)
    best, count = {}, {}
    for r in recs:
        sd = r.get("snap_day")
        if sd is None or not (lo <= sd <= hi):
            continue
        if r.get("end_utc") is not None and r["end_utc"] < cut:
            continue
        k = (r["unit"], r["start_utc"])
        count[k] = count.get(k, 0) + 1
        order = (sd, r.get("posted") or sd)
        if k not in best or order >= best[k][0]:
            best[k] = (order, r)
    out = []
    for k, (_, r) in best.items():
        x = dict(r)
        x["n_snap"] = count[k]
        out.append(x)
    out.sort(key=lambda x: (x["start_utc"], x["unit"]))
    return out


def shift_records(recs, hours):
    out = []
    for r in recs:
        x = dict(r)
        x["start_utc"] = r["start_utc"] + dt.timedelta(hours=hours)
        if r.get("end_utc") is not None:
            x["end_utc"] = r["end_utc"] + dt.timedelta(hours=hours)
        out.append(x)
    return out


# ---------------------------------------------------------------- matching
def ratio(mw, cap):
    if mw is None or cap is None or mw <= 0 or cap <= 0:
        return None
    return mw / cap


def ratio_ok(mw, cap):
    q = ratio(mw, cap)
    return q is not None and RATIO_LO <= q <= RATIO_HI


def event_trips(trips, window):
    return [t for t in trips if t["fclass"] in FOSSIL and t["cap"] is not None and t["cap"] >= MIN_MW
            and window[0] <= t["start_utc"] < window[1]]


def eligible(r, window):
    """Full forced fossil outage of at least MIN_MW starting in the window (recall denominator)."""
    return (r["fclass"] in FOSSIL and r["forced"] and r["mw_max"] is not None and r["mw_max"] >= MIN_MW
            and r["mw_avail"] is not None and r["mw_avail"] <= FULL_FRAC * r["mw_max"]
            and window[0] <= r["start_utc"] < window[1])


def candidates(trips, recs, shift_h=0.0, tol_h=TOL_H):
    """(|dt| hours, |ln size ratio|, trip index, record index) for every allowed pair, sorted."""
    out = []
    sh = dt.timedelta(hours=shift_h)
    for i, t in enumerate(trips):
        for j, r in enumerate(recs):
            if r["fclass"] is None or r["fclass"] != t["fclass"]:
                continue
            d = abs((r["start_utc"] + sh - t["start_utc"]).total_seconds()) / 3600.0
            if d > tol_h:
                continue
            q = ratio(r["mw_red"], t["cap"])
            if q is None or not (RATIO_LO <= q <= RATIO_HI):
                continue
            out.append((d, abs(math.log(q)), i, j))
    out.sort()
    return out


def match(trips, recs, shift_h=0.0, tol_h=TOL_H):
    """One-to-one greedy matching: smallest time difference first, ties by size ratio
    closest to 1 (smallest |ln ratio|). -> [(trip index, record index)]."""
    used_t, used_r, pairs = set(), set(), []
    for _, _, i, j in candidates(trips, recs, shift_h, tol_h):
        if i in used_t or j in used_r:
            continue
        used_t.add(i)
        used_r.add(j)
        pairs.append((i, j))
    return pairs


def unmatched_large(trips, recs, tol_h=LARGE_TOL_H):
    """Trips of at least LARGE_MW with no record of the same fuel class (any outage type)
    starting within tol_h hours at size ratio 0.25-4. -> (number of large trips, unmatched list)."""
    large = [t for t in trips if t["cap"] >= LARGE_MW]
    out = []
    for t in large:
        hit = False
        for r in recs:
            if r["fclass"] is None or r["fclass"] != t["fclass"]:
                continue
            if abs((r["start_utc"] - t["start_utc"]).total_seconds()) > tol_h * 3600.0:
                continue
            if ratio_ok(r["mw_red"], t["cap"]):
                hit = True
                break
        if not hit:
            out.append(t)
    return len(large), out


def o_curve(recs, hours, window_end):
    """O_e(h): MW reduction of fossil forced records active at hour h (start <= h < end;
    end = actual, else planned, else the window end)."""
    curve = []
    for h in hours:
        s = 0.0
        for r in recs:
            if r["fclass"] not in FOSSIL or not r["forced"] or r["mw_red"] is None or r["mw_red"] <= 0:
                continue
            end = r["end_utc"] if r.get("end_utc") is not None else window_end
            if r["start_utc"] <= h < end:
                s += r["mw_red"]
        curve.append(s)
    return curve


def pearson(xs, ys):
    n = len(xs)
    if n != len(ys) or n < 3:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sxx = sum((a - mx) ** 2 for a in xs)
    syy = sum((b - my) ** 2 for b in ys)
    if sxx == 0 or syy == 0:
        return None
    return sxy / (sxx * syy) ** 0.5


def overlaps(a, b):
    return a[0] < b[1] and b[0] < a[1]


def choose_control(name, events=EVENTS):
    """First shift in CONTROL_SHIFTS_D whose window overlaps no outage-1 event and not
    Winter Storm Heather, with all its snapshot days inside SNAP_MIN..SNAP_MAX.
    -> (shift in days, control window) or (None, None)."""
    w = events[name]
    for s in CONTROL_SHIFTS_D:
        c = (w[0] + dt.timedelta(days=s), w[1] + dt.timedelta(days=s))
        if any(overlaps(c, ew) for ew in events.values()) or overlaps(c, HEATHER):
            continue
        lo, hi = snapshot_days(c)
        if lo < SNAP_MIN or hi > SNAP_MAX:
            continue
        return s, c
    return None, None


def event_scores(trips, recs, window, control_recs=None, control_shift_d=None, tol_h=TOL_H):
    """Precision, recall, placebo precision and unmatched-large share for one event.
    recs: the event's deduplicated records; control_recs: the control window's, which are
    moved back onto the event window by -control_shift_d days for the placebo."""
    T = event_trips(trips, window)
    pairs = match(T, recs, tol_h=tol_h)
    matched_r = {j for _, j in pairs}
    elig = [j for j, r in enumerate(recs) if eligible(r, window)]
    recalled = sum(1 for j in elig if j in matched_r)
    out = {"n_trips": len(T), "matched": len(pairs), "precision": (len(pairs) / len(T)) if T else None,
           "n_eligible": len(elig), "recalled": recalled,
           "recall": (recalled / len(elig)) if elig else None, "pairs": pairs, "trips": T}
    if control_recs is not None and control_shift_d is not None:
        pp = match(T, control_recs, shift_h=-24.0 * control_shift_d, tol_h=tol_h)
        out["placebo_matched"] = len(pp)
        out["placebo_precision"] = (len(pp) / len(T)) if T else None
    else:
        out["placebo_matched"] = out["placebo_precision"] = None
    nl, um = unmatched_large(T, recs)
    out["n_large"], out["large_unmatched"] = nl, um
    out["U"] = (len(um) / nl) if nl else None
    return out


def score(ev, events=TRUTH2_EVENTS):
    """W1..W5 as True (held), False (failed) or None (not scorable). ev: {event: {"n_trips",
    "precision", "placebo_precision", "n_eligible", "recall", "r", "n_large", "U"}}."""
    e = [ev[k] for k in events]
    s = {}
    w1 = all(x["n_trips"] >= MIN_TRIPS_W1 for x in e)
    s["W1"] = all(x["precision"] >= W1_BAR for x in e) if w1 else None
    if w1 and all(x["placebo_precision"] is not None for x in e):
        s["W2"] = all((x["precision"] > 0) if x["placebo_precision"] == 0
                      else (x["precision"] >= W2_FACTOR * x["placebo_precision"]) for x in e)
    else:
        s["W2"] = None
    s["W3"] = (all(x["recall"] >= W3_BAR for x in e)
               if all(x["n_eligible"] >= MIN_ELIG_W3 for x in e) else None)
    s["W4"] = all(x["r"] >= W4_BAR for x in e) if all(x["r"] is not None for x in e) else None
    a, b = ev["E2022"], ev["E2026"]
    s["W5"] = (b["U"] < a["U"]) if (a["n_large"] >= MIN_LARGE_W5 and b["n_large"] >= MIN_LARGE_W5) else None
    return s


def distinct(recs, key):
    out = {}
    for r in recs:
        v = r.get(key)
        v = "" if v is None else str(v)
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items()))
