# SPDX-License-Identifier: Apache-2.0
"""truth-3 core: label EPA (CEMS) plant trips as failure or shutdown with ERCOT's own
telemetered unit status from the 60-Day SCED Disclosure (NP3-965-ER).

Standard library only, so it can be tested anywhere. The plan, with every definition and
prediction, is docs/truth3-plan.md (Pre-registration id: truth-3), on main of
munimtechnologies/cold-outages before any SCED file of the K, event or control windows was
opened.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.
"""
import csv
import datetime as dt
import math

UTC = dt.timezone.utc
HOUR_S = 3600

FAIL_STATUSES = frozenset({"OUT", "EMRSWGR"})
NON_FOSSIL_PREFIXES = ("WIND", "PVGR", "SOLAR", "NUC", "HYDRO", "PWRSTR", "ESR", "RENEW")
BIT_FAIL, BIT_OFF, BIT_ON = 1, 2, 4

LABEL_BEFORE_H = 1          # label window [i - 1 h, i + 3 h)
LABEL_AFTER_H = 3
VARIANT_AFTER_H = (1, 6)    # ungraded variants: [i - 1 h, i + 1 h) and [i - 1 h, i + 6 h)

R_MIN = 0.80                # crosswalk: best r at least this ...
MARGIN = 0.05               # ... and this much above the best r at any other station prefix
MIN_POS_HOURS = 200         # CEMS hours with load > 0 in K needed to try a match
MIN_COMMON_HOURS = 24       # execution choice: r needs at least 24 shared hours

PEAK_DAYS = 3
SCORE_MIN = {"X2": 30, "X3": 30, "X4": 30, "X5": 20}
P_STATED = {"X1": 0.55, "X2": 0.30, "X3": 0.45, "X4": 0.60, "X5": 0.40, "X6": 0.40}


def d(y, m, day):
    return dt.datetime(y, m, day, tzinfo=UTC)


# UTC, end exclusive (docs/truth3-plan.md, "Windows").
WINDOWS = {
    "E2025": (d(2025, 1, 3), d(2025, 1, 25)),
    "E2026": (d(2026, 1, 22), d(2026, 2, 3)),
    "C2025": (d(2024, 12, 6), d(2024, 12, 28)),
    "C2026": (d(2025, 12, 25), d(2026, 1, 6)),
}
EVENTS = ("E2025", "E2026")
CONTROLS = ("C2025", "C2026")
K_WINDOW = (d(2025, 10, 1), d(2025, 12, 1))


def ehour(x):
    return int(x.timestamp()) // HOUR_S


def hour_iso(h):
    return dt.datetime.fromtimestamp(h * HOUR_S, tz=UTC).isoformat()


def wanted_op_days(start, end, pad=1):
    """Central operating days to read for a UTC window [start, end): every calendar date
    from start.date() - pad to (end - 1 s).date() + pad."""
    a = start.date() - dt.timedelta(days=pad)
    b = (end - dt.timedelta(seconds=1)).date() + dt.timedelta(days=pad)
    out = []
    while a <= b:
        out.append(a)
        a += dt.timedelta(days=1)
    return out


def guess_op_day(publish):
    """ERCOT posts each 60-day SCED file 60 days after its operating day."""
    return dt.date.fromisoformat(publish[:10]) - dt.timedelta(days=60)


def is_fossil(rtype):
    t = (rtype or "").strip().upper()
    return bool(t) and not t.startswith(NON_FOSSIL_PREFIXES)


def station(resource):
    return resource.split("_", 1)[0]


def status_bit(status):
    s = (status or "").strip().upper()
    if s in FAIL_STATUSES:
        return BIT_FAIL
    if s.startswith("OFF"):
        return BIT_OFF
    return BIT_ON


# ---------------------------------------------------------------- time

def _nth_sunday(year, month, n):
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))


def central_to_utc(local, repeated=False):
    """Naive US Central prevailing time -> aware UTC. `repeated` marks the second 01:xx
    hour on the day daylight time ends (ERCOT's Repeated Hour Flag = Y)."""
    y = local.year
    start = dt.datetime.combine(_nth_sunday(y, 3, 2), dt.time(2))
    amb = dt.datetime.combine(_nth_sunday(y, 11, 1), dt.time(1))
    if local < start:
        off = 6
    elif local < amb:
        off = 5
    elif local < amb + dt.timedelta(hours=1):
        off = 6 if repeated else 5
    else:
        off = 6
    return (local + dt.timedelta(hours=off)).replace(tzinfo=UTC)


# ---------------------------------------------------------------- SCED parsing

NEEDED = ("SCED Time Stamp", "Resource Name", "Resource Type", "HSL",
          "Telemetered Resource Status", "Telemetered Net Output")
REPEAT = "Repeated Hour Flag"   # optional; treated as "N" when a file lacks it


def norm(name):
    return " ".join(str(name).split())


def to_float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def iter_gen_rows(lines):
    """Rows of a 60d_SCED_Gen_Resource_Data CSV (an iterable of text lines) as
    (utc_epoch_seconds, resource, type, status, hsl, net_output, local_date_text)."""
    reader = csv.reader(lines)
    header = [norm(h) for h in next(reader)]
    idx = {h: i for i, h in enumerate(header)}
    missing = [c for c in NEEDED if c not in idx]
    if missing:
        raise ValueError("missing columns: %s" % missing)
    its, iname, ityp, ihsl, ist, iout = (idx[c] for c in NEEDED)
    irep = idx.get(REPEAT)
    width = max(its, iname, ityp, ihsl, ist, iout, irep if irep is not None else 0) + 1
    cache = {}
    for row in reader:
        if len(row) < width:
            continue
        ts = row[its].strip()
        if not ts:
            continue
        key = (ts, irep is not None and row[irep].strip().upper() == "Y")
        e = cache.get(key)
        if e is None:
            local = dt.datetime.strptime(ts, "%m/%d/%Y %H:%M:%S")
            e = int(central_to_utc(local, key[1]).timestamp())
            cache[key] = e
        yield (e, row[iname].strip(), row[ityp].strip().upper(), row[ist].strip().upper(),
               to_float(row[ihsl].strip()), to_float(row[iout].strip()), ts[:10])


class SCEDAgg:
    """Aggregates SCED rows. Ranges are [h0, h1) in epoch hours.
    k_range: hourly mean Telemetered Net Output of fossil resources (crosswalk).
    label_ranges: per fossil resource and hour, OR of status bits; fossil OUT+EMRSWGR HSL per hour.
    table_range: unit-level ON -> OUT/EMRSWGR transitions of all types and OUT capacity by type
    (rows before table_start only set each resource's last state)."""

    def __init__(self, k_range=None, label_ranges=(), table_range=None, table_start=None):
        self.k = k_range
        self.lab = list(label_ranges)
        self.table = table_range
        self.table_start = table_start if table_start is not None else (table_range[0] if table_range else None)
        self.k_sum = {}          # res -> {h: [sum, n]}
        self.mask = {}           # res -> {h: bits}
        self.runs = {}           # h -> set of SCED timestamps seen (label/table ranges)
        self.fossil_out = {}     # h -> HSL summed over fossil rows in OUT/EMRSWGR
        self.type_out = {}       # (type, h) -> OUT capacity summed (HSL, or last on-line HSL if 0)
        self.types = {}          # res -> type
        self.last = {}           # res -> (status, hsl)
        self.last_on_hsl = {}    # res -> last HSL > 0 while not OUT/EMRSWGR
        self.transitions = []    # dicts
        self.open_tr = {}        # res -> index into transitions

    def _in(self, h, rng):
        return rng is not None and rng[0] <= h < rng[1]

    def _in_lab(self, h):
        for a, b in self.lab:
            if a <= h < b:
                return True
        return False

    def feed(self, rows):
        """rows: iterable of iter_gen_rows tuples (one operating day). Days must be fed in
        time order for the transition table."""
        table_rows = []
        for e, res, typ, st, hsl, out, _ in rows:
            h = e // HOUR_S
            self.types[res] = typ
            fossil = is_fossil(typ)
            if fossil and self._in(h, self.k) and out is not None:
                cell = self.k_sum.setdefault(res, {}).setdefault(h, [0.0, 0])
                cell[0] += out
                cell[1] += 1
            if self._in_lab(h):
                self.runs.setdefault(h, set()).add(e)
                if fossil:
                    m = self.mask.setdefault(res, {})
                    m[h] = m.get(h, 0) | status_bit(st)
                    if st in FAIL_STATUSES:
                        self.fossil_out[h] = self.fossil_out.get(h, 0.0) + (hsl or 0.0)
            if self.table is not None and self.table_start - 24 <= h < self.table[1]:
                table_rows.append((res, e, typ, st, hsl))
        if table_rows:
            table_rows.sort(key=lambda r: (r[0], r[1]))
            for res, e, typ, st, hsl in table_rows:
                self._step(res, e, typ, st, hsl)

    def _step(self, res, e, typ, st, hsl):
        h = e // HOUR_S
        in_table = self.table_start <= h < self.table[1]
        prev = self.last.get(res)
        failing = st in FAIL_STATUSES
        if not failing and hsl and hsl > 0:
            self.last_on_hsl[res] = hsl
        if in_table:
            self.runs.setdefault(h, set()).add(e)
            if failing:
                capmw = hsl if hsl and hsl > 0 else self.last_on_hsl.get(res, 0.0)
                self.type_out[(typ, h)] = self.type_out.get((typ, h), 0.0) + capmw
            if failing and prev is not None and prev[0].startswith("ON"):
                self.open_tr[res] = len(self.transitions)
                self.transitions.append({
                    "resource": res, "type": typ, "out_utc": dt.datetime.fromtimestamp(e, tz=UTC).isoformat(),
                    "from_status": prev[0], "to_status": st,
                    "hsl_before_mw": prev[1] if prev[1] is not None else "",
                    "back_utc": "", "back_status": ""})
            elif not failing and res in self.open_tr:
                t = self.transitions[self.open_tr.pop(res)]
                t["back_utc"] = dt.datetime.fromtimestamp(e, tz=UTC).isoformat()
                t["back_status"] = st
        elif not failing and res in self.open_tr:
            self.open_tr.pop(res)
        self.last[res] = (st, hsl)

    def hourly_mean_output(self, res, hours):
        cells = self.k_sum.get(res, {})
        out = []
        for h in hours:
            c = cells.get(h)
            out.append(c[0] / c[1] if c and c[1] else None)
        return out

    def fossil_out_mean(self, h):
        """Mean over SCED runs in hour h of fossil OUT+EMRSWGR HSL; None if no runs."""
        n = len(self.runs.get(h, ()))
        if n == 0:
            return None
        return self.fossil_out.get(h, 0.0) / n

    def type_out_mean(self, typ, h):
        n = len(self.runs.get(h, ()))
        if n == 0:
            return None
        return self.type_out.get((typ, h), 0.0) / n


# ---------------------------------------------------------------- crosswalk

def pearson(xs, ys, min_n=MIN_COMMON_HOURS):
    """(r, n) over positions where both are not None; r None if n < min_n or no variance."""
    n = 0
    sx = sy = sxx = syy = sxy = 0.0
    for x, y in zip(xs, ys):
        if x is None or y is None:
            continue
        n += 1
        sx += x
        sy += y
        sxx += x * x
        syy += y * y
        sxy += x * y
    if n < min_n:
        return None, n
    vx = sxx - sx * sx / n
    vy = syy - sy * sy / n
    if vx <= 1e-9 * max(1.0, sxx) or vy <= 1e-9 * max(1.0, syy):
        return None, n
    return (sxy - sx * sy / n) / math.sqrt(vx * vy), n


def match_unit(xs, sced):
    """xs: CEMS hourly load in K (None = no row). sced: {resource: hourly mean output list}.
    Returns a dict with the plan's decision."""
    pos = sum(1 for x in xs if x is not None and x > 0)
    res = {"pos_hours": pos, "resource": "", "r": None, "r_other_station": None,
           "second_resource": "", "matched": False, "reason": ""}
    if pos < MIN_POS_HOURS:
        res["reason"] = "fewer than %d hours with load > 0 in K" % MIN_POS_HOURS
        return res
    scored = []
    for name in sorted(sced):
        r, _ = pearson(xs, sced[name])
        if r is not None:
            scored.append((-r, name))
    if not scored:
        res["reason"] = "no resource with a defined r"
        return res
    scored.sort()
    best_r, best = -scored[0][0], scored[0][1]
    other = [(-nr, nm) for nr, nm in scored if station(nm) != station(best)]
    res["resource"], res["r"] = best, best_r
    if other:
        res["r_other_station"], res["second_resource"] = other[0][0], other[0][1]
    if best_r < R_MIN:
        res["reason"] = "best r below %.2f" % R_MIN
    elif other and best_r - other[0][0] < MARGIN:
        res["reason"] = "margin over another station below %.2f" % MARGIN
    else:
        res["matched"] = True
        res["reason"] = "matched"
    return res


# ---------------------------------------------------------------- labels and scores

def label(mask, i, before=LABEL_BEFORE_H, after=LABEL_AFTER_H):
    """mask: {epoch hour: status bits} of the trip's resource; i: trip start hour."""
    bits = 0
    for h in range(i - before, i + after):
        bits |= mask.get(h, 0)
    if bits & BIT_FAIL:
        return "FAIL"
    if bits & BIT_OFF:
        return "SHUT"
    return "OTHER"


def f_share(labels):
    """(F, fail, shut): F = FAIL / (FAIL + SHUT), None when there are none."""
    fail = sum(1 for x in labels if x == "FAIL")
    shut = sum(1 for x in labels if x == "SHUT")
    return (fail / (fail + shut) if fail + shut else None), fail, shut


def peak_days(hourly, n=PEAK_DAYS):
    """hourly: {epoch hour: value or None}. The n UTC dates with the largest daily mean of
    the non-None values (ties: earlier date first)."""
    by_day = {}
    for h, v in hourly.items():
        if v is None:
            continue
        day = dt.datetime.fromtimestamp(h * HOUR_S, tz=UTC).date()
        by_day.setdefault(day, []).append(v)
    means = sorted(((-(sum(v) / len(v)), day) for day, v in by_day.items()))
    return [day for _, day in means[:n]]


def score(x1_share, ev_labels, ctl_labels, peak_labels, x6_rs):
    """Return {id: {"value": ..., "held": True/False/None, "n": ...}} for X1..X6."""
    out = {}
    out["X1"] = {"value": x1_share, "held": None if x1_share is None else x1_share >= 0.60}
    fe, a, b = f_share(ev_labels)
    fc, c, e = f_share(ctl_labels)
    out["X2"] = {"value": fe, "n": a + b,
                 "held": (fe >= 0.50) if (a + b >= SCORE_MIN["X2"]) else None}
    ok3 = a + b >= SCORE_MIN["X3"] and c + e >= SCORE_MIN["X3"] and fe is not None and fc is not None
    out["X3"] = {"value": [fe, fc], "n": [a + b, c + e], "held": (fe >= 1.5 * fc) if ok3 else None}
    out["X4"] = {"value": fc, "n": c + e,
                 "held": (fc <= 0.35) if (c + e >= SCORE_MIN["X4"]) else None}
    fp, g, k = f_share(peak_labels)
    out["X5"] = {"value": fp, "n": g + k,
                 "held": (fp >= 0.60) if (g + k >= SCORE_MIN["X5"]) else None}
    vals = [x6_rs.get(ev) for ev in EVENTS]
    out["X6"] = {"value": dict(x6_rs),
                 "held": None if any(v is None for v in vals) else all(v >= 0.60 for v in vals)}
    for k_, v in out.items():
        v["p_stated"] = P_STATED[k_]
    return out


def brier(scores):
    """Mean Brier score over scorable predictions, and the count."""
    xs = [(v["p_stated"] - (1.0 if v["held"] else 0.0)) ** 2 for v in scores.values() if v["held"] is not None]
    return (sum(xs) / len(xs) if xs else None), len(xs)
