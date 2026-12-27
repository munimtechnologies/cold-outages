# SPDX-License-Identifier: Apache-2.0
"""truth-4 core: unit-level failure rates of every ERCOT thermal generation resource from the
operator's own telemetered resource status in the public 60-Day SCED Disclosure (NP3-965-ER).

Standard library only. The plan, with every definition and prediction, is docs/truth4-plan.md
(Pre-registration id: truth-4) on main of munimtechnologies/cold-outages; the job opens no SCED
day for truth-4 before that file is public.

Definitions (docs/truth4-plan.md, "Definitions"):
- status class: ONL (any ON* status, STARTUP, SHUTDOWN, FRRSUP), OUT, EMRSW (EMRSWGR: a switchable
  unit serving another grid, NOT a failure), EMR (other EMR*), OFF (OFF*, anything else).
- unit: a non-combined-cycle resource, or a combined-cycle train (configurations NAME_<digits>
  merged; the train is on-line if any configuration is, OUT only if every configuration is OUT).
- UT event (unavailability trip): the unit leaves on-line (its previous on-line snapshot at most
  60 min earlier) and OUT is telemetered at a snapshot at most 60 min after the last on-line
  snapshot, before any return to on-line.
- hot: output at the last on-line snapshot >= 50% of its HSL (or of the unit's max HSL if 0).
- service time: each snapshot counts until the next one, at most 20 min.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.
"""
import datetime as dt
import math

UTC = dt.timezone.utc

NON_THERMAL_PREFIXES = ("WIND", "PVGR", "SOLAR", "HYDRO", "PWRSTR", "ESR", "RENEW")
ONLINE_EXTRA = frozenset({"STARTUP", "SHUTDOWN", "FRRSUP"})
CLASSES = ("ONL", "OUT", "EMRSW", "EMR", "OFF")

GAP_MAX_S = 20 * 60          # a snapshot stands for at most 20 minutes
LINK_S = 60 * 60             # leave link and OUT look-ahead
CAP_OUT_S = 168 * 3600       # forced-outage hours per event are capped at 7 days
HOT_SHARE = 0.5
FLAG_MIN_LEAVES = 20         # "OUT used as ordinary off" flag
FLAG_UT_SHARE = 0.5
ELIG_SERVICE_H = 1000.0
HALF_MIN_H = 1000.0
SPLIT = dt.datetime(2025, 6, 1, tzinfo=UTC)
SPLIT_E = int(SPLIT.timestamp())

P_STATED = {"Q1": 0.85, "Q2": 0.70, "Q3": 0.50, "Q4": 0.50, "Q5": 0.60,
            "Q6": 0.70, "Q7": 0.45, "Q8": 0.50, "Q9": 0.50}


def is_thermal(rtype):
    t = (rtype or "").strip().upper()
    return bool(t) and not t.startswith(NON_THERMAL_PREFIXES)


def type_group(rtype):
    t = (rtype or "").strip().upper()
    if t.startswith("CL"):
        return "COAL"
    if t.startswith("GS"):
        return "GAS_STEAM"
    if t.startswith("CC"):
        return "CC"
    if t.startswith("SC"):
        return "SC"
    if t.startswith("NUC"):
        return "NUC"
    return "OTHER"


def status_class(status):
    s = (status or "").strip().upper()
    if s.startswith("ON") or s in ONLINE_EXTRA:
        return "ONL"
    if s == "OUT":
        return "OUT"
    if s == "EMRSWGR":
        return "EMRSW"
    if s.startswith("EMR"):
        return "EMR"
    return "OFF"


def unit_key(resource, rtype):
    """Combined-cycle configurations NAME_<digits> -> train NAME; others unchanged."""
    if (rtype or "").strip().upper().startswith("CC"):
        head, sep, tail = resource.rpartition("_")
        if sep and head and tail.isdigit():
            return head
    return resource


def station(key):
    return key.split("_", 1)[0]


def combine(classes):
    """Status class of a unit from the classes of its configurations at one snapshot."""
    cs = set(classes)
    if "ONL" in cs:
        return "ONL"
    if cs == {"OUT"}:
        return "OUT"
    if "EMRSW" in cs:
        return "EMRSW"
    if cs and cs <= {"OUT", "EMR"}:
        return "EMR"
    return "OFF"


def season(e):
    m = dt.datetime.fromtimestamp(e, tz=UTC).month
    if m in (12, 1, 2):
        return "DJF"
    if m in (6, 7, 8):
        return "JJA"
    return "OTH"


def half(e):
    return "H1" if e < SPLIT_E else "H2"


def day_snapshots(rows):
    """rows: (epoch_s, resource, type, status, hsl, output, local_date) of one operating day.
    Returns {unit key: [(e, class, hsl, output), ...] sorted by e}, {unit key: type},
    {unit key: set of resources}. Thermal resources only."""
    cells = {}
    types = {}
    members = {}
    for e, res, typ, st, hsl, out, _ in rows:
        if not is_thermal(typ):
            continue
        k = unit_key(res, typ)
        types.setdefault(k, typ)
        members.setdefault(k, set()).add(res)
        cells.setdefault(k, {}).setdefault(e, []).append((status_class(st), hsl, out))
    snaps = {}
    for k, by_e in cells.items():
        lst = []
        for e in sorted(by_e):
            parts = by_e[e]
            cls = combine([p[0] for p in parts])
            on = [p for p in parts if p[0] == "ONL"]
            src = on if on else parts
            hs = [p[1] for p in src if p[1] is not None]
            hsl = max(hs) if hs else None
            out = sum(p[2] for p in on if p[2] is not None) if on else 0.0
            lst.append((e, cls, hsl, out))
        snaps[k] = lst
    return snaps, types, members


class Unit:
    """Status history of one unit, fed snapshot by snapshot in time order."""

    def __init__(self, key, rtype):
        self.key = key
        self.rtype = rtype
        self.group = type_group(rtype)
        self.members = set()
        self.max_hsl = 0.0
        self.prev = None
        self.pending = None
        self.open_out = None
        self.sec = {c: 0 for c in CLASSES}
        self.svc = {"H1": 0, "H2": 0, "DJF": 0, "JJA": 0, "OTH": 0}
        self.starts = 0
        self.leaves = 0
        self.gap_skips = 0
        self.emrsw_events = 0
        self.events = []
        self.first_e = None

    def step(self, e, cls, hsl, out):
        if self.first_e is None:
            self.first_e = e
        if hsl is not None and hsl > self.max_hsl:
            self.max_hsl = hsl
        p = self.prev
        if p is not None:
            gap = e - p[0]
            if gap <= 0:
                return
            dur = min(gap, GAP_MAX_S)
            self.sec[p[1]] += dur
            if p[1] == "ONL":
                self.svc[half(p[0])] += dur
                self.svc[season(p[0])] += dur
        if self.pending is not None:
            pd = self.pending
            if e > pd["deadline"] or cls == "ONL":
                self._resolve_normal()
            elif cls == "OUT":
                self._confirm(e)
            elif cls == "EMRSW":
                pd["emrsw"] = True
        if self.open_out is not None and cls != "OUT":
            self.events[self.open_out]["back_e"] = e
            self.open_out = None
        if cls == "ONL":
            if p is not None and p[1] != "ONL":
                self.starts += 1
        elif p is not None and p[1] == "ONL":
            if e - p[0] <= LINK_S:
                self.leaves += 1
                self.pending = {"t0": p[0], "hsl0": p[2], "out0": p[3],
                                "deadline": p[0] + LINK_S, "emrsw": cls == "EMRSW"}
                if cls == "OUT":
                    self._confirm(e)
            else:
                self.gap_skips += 1
        self.prev = (e, cls, hsl, out)

    def _confirm(self, e):
        pd = self.pending
        self.pending = None
        hsl0 = pd["hsl0"] or 0.0
        out0 = pd["out0"] or 0.0
        ref = hsl0 if hsl0 > 0 else self.max_hsl
        self.events.append({"t0": pd["t0"], "out_e": e, "hsl0": hsl0, "out0": out0,
                            "hot": bool(ref > 0 and out0 >= HOT_SHARE * ref),
                            "via_emrsw": pd["emrsw"], "back_e": None})
        self.open_out = len(self.events) - 1

    def _resolve_normal(self):
        if self.pending is not None and self.pending["emrsw"]:
            self.emrsw_events += 1
        self.pending = None

    def finish(self):
        self._resolve_normal()

    def summary(self):
        svc_s = self.sec["ONL"]
        svc_h = svc_s / 3600.0
        ut = len(self.events)
        end_e = self.prev[0] if self.prev else 0
        foh_s = 0
        durs = []
        for ev in self.events:
            back = ev["back_e"] if ev["back_e"] is not None else end_e
            foh_s += max(0, min(back, ev["out_e"] + CAP_OUT_S) - ev["out_e"])
            if ev["back_e"] is not None:
                durs.append((ev["back_e"] - ev["out_e"]) / 3600.0)
        durs.sort()
        med = None
        if durs:
            n = len(durs)
            med = durs[n // 2] if n % 2 else (durs[n // 2 - 1] + durs[n // 2]) / 2.0

        def cnt(fn):
            return sum(1 for ev in self.events if fn(ev))

        s = {"unit": self.key, "station": station(self.key), "type": self.rtype, "group": self.group,
             "configs": len(self.members), "max_hsl_mw": round(self.max_hsl, 1),
             "service_h": round(svc_h, 2), "out_h": round(self.sec["OUT"] / 3600.0, 2),
             "starts": self.starts, "leaves": self.leaves, "gap_skips": self.gap_skips,
             "ut_events": ut, "hot_events": cnt(lambda ev: ev["hot"]),
             "emrsw_events": self.emrsw_events,
             "rate_per_1000h": round(1000.0 * ut / svc_h, 4) if svc_h > 0 else None,
             "ut_per_100_starts": round(100.0 * ut / self.starts, 4) if self.starts else None,
             "foh_capped_h": round(foh_s / 3600.0, 2),
             "efor_like": round(foh_s / (foh_s + svc_s), 5) if (foh_s + svc_s) > 0 else None,
             "median_out_h": None if med is None else round(med, 2),
             "censored_events": cnt(lambda ev: ev["back_e"] is None)}
        for k in ("H1", "H2", "DJF", "JJA", "OTH"):
            s["service_h_" + k] = round(self.svc[k] / 3600.0, 2)
        s["ut_H1"] = cnt(lambda ev: half(ev["t0"]) == "H1")
        s["ut_H2"] = ut - s["ut_H1"]
        for k in ("DJF", "JJA", "OTH"):
            s["ut_" + k] = cnt(lambda ev, k=k: season(ev["t0"]) == k)
        s["flag_out_as_off"] = bool(self.leaves >= FLAG_MIN_LEAVES and ut >= FLAG_UT_SHARE * self.leaves)
        s["eligible"] = bool(svc_h >= ELIG_SERVICE_H)
        return s


class Fleet:
    """All units; feed operating days in time order."""

    def __init__(self):
        self.units = {}

    def feed_day(self, rows):
        snaps, types, members = day_snapshots(rows)
        for k in sorted(snaps):
            u = self.units.get(k)
            if u is None:
                u = self.units[k] = Unit(k, types[k])
            u.members |= members[k]
            for e, cls, hsl, out in snaps[k]:
                u.step(e, cls, hsl, out)

    def finish(self):
        for u in self.units.values():
            u.finish()
        return [self.units[k].summary() for k in sorted(self.units)]


# ---------------------------------------------------------------- statistics and scores

def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def pearson(xs, ys):
    n = len(xs)
    if n < 3:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx <= 0 or syy <= 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(sxx * syy)


def spearman(xs, ys):
    return pearson(ranks(xs), ranks(ys))


def _rate(units, key_ev="ut_events", key_h="service_h"):
    ev = sum(u[key_ev] for u in units)
    h = sum(u[key_h] for u in units)
    return (1000.0 * ev / h if h > 0 else None), ev, h


def score(summaries, coverage_share):
    pool = [s for s in summaries if s["eligible"]]
    unf = [s for s in pool if not s["flag_out_as_off"]]
    out = {}
    out["Q1"] = {"value": coverage_share,
                 "held": None if coverage_share is None else coverage_share >= 0.95}
    tot = sum(s["ut_events"] for s in unf)
    out["Q2"] = {"value": tot, "n": len(unf), "held": tot >= 1000 if unf else None}
    fl = (len(pool) - len(unf)) / len(pool) if pool else None
    out["Q3"] = {"value": fl, "n": len(pool), "held": (fl <= 0.10) if len(pool) >= 30 else None}
    cs = sorted((s["ut_events"] for s in unf), reverse=True)
    k = int(math.ceil(len(cs) / 10.0))
    top = (sum(cs[:k]) / tot) if tot else None
    out["Q4"] = {"value": top, "n": [k, len(cs)], "held": (top >= 0.40) if tot >= 100 else None}
    r_sc, e_sc, h_sc = _rate([s for s in unf if s["group"] in ("COAL", "GAS_STEAM")])
    r_cc, e_cc, h_cc = _rate([s for s in unf if s["group"] == "CC"])
    ok5 = r_sc is not None and r_cc is not None and h_sc >= 10000 and h_cc >= 10000 and e_sc + e_cc >= 20
    out["Q5"] = {"value": [r_sc, r_cc], "n": [e_sc, e_cc], "held": (r_sc >= r_cc) if ok5 else None}
    sc = [s for s in unf if s["group"] == "SC"]
    st = sum(s["starts"] for s in sc)
    ev = sum(s["ut_events"] for s in sc)
    v6 = 100.0 * ev / st if st else None
    out["Q6"] = {"value": v6, "n": st, "held": (0.5 <= v6 <= 5.0) if st >= 500 else None}
    r_w, e_w, _ = _rate(unf, "ut_DJF", "service_h_DJF")
    r_s, e_s, _ = _rate(unf, "ut_JJA", "service_h_JJA")
    ok7 = r_w is not None and r_s is not None and r_s > 0 and e_w >= 30 and e_s >= 30
    out["Q7"] = {"value": [r_w, r_s], "n": [e_w, e_s],
                 "held": (r_w >= 1.25 * r_s) if ok7 else None}
    both = [s for s in unf if s["service_h_H1"] >= HALF_MIN_H and s["service_h_H2"] >= HALF_MIN_H]
    x = [s["ut_H1"] / s["service_h_H1"] for s in both]
    y = [s["ut_H2"] / s["service_h_H2"] for s in both]
    rho = spearman(x, y) if len(both) >= 3 else None
    out["Q8"] = {"value": rho, "n": len(both),
                 "held": (rho >= 0.40) if (len(both) >= 30 and rho is not None) else None}
    hot = sum(s["hot_events"] for s in unf)
    v9 = hot / tot if tot else None
    out["Q9"] = {"value": v9, "n": tot, "held": (v9 >= 0.30) if tot >= 100 else None}
    for q, v in out.items():
        v["p_stated"] = P_STATED[q]
    return out


def brier(scores):
    xs = [(v["p_stated"] - (1.0 if v["held"] else 0.0)) ** 2 for v in scores.values() if v["held"] is not None]
    return (sum(xs) / len(xs) if xs else None), len(xs)


def plants(summaries, names=None):
    """Roll units up to ERCOT station codes (eligible, unflagged units only in the rates)."""
    names = names or {}
    by = {}
    for s in summaries:
        p = by.setdefault(s["station"], {"station": s["station"], "plant_name": names.get(s["station"], ""),
                                         "units": 0, "units_rated": 0, "groups": set(), "max_hsl_mw": 0.0,
                                         "service_h": 0.0, "ut_events": 0, "hot_events": 0,
                                         "foh_capped_h": 0.0, "flagged_units": 0})
        p["units"] += 1
        p["groups"].add(s["group"])
        p["max_hsl_mw"] += s["max_hsl_mw"]
        if s["flag_out_as_off"]:
            p["flagged_units"] += 1
        if s["eligible"] and not s["flag_out_as_off"]:
            p["units_rated"] += 1
            p["service_h"] += s["service_h"]
            p["ut_events"] += s["ut_events"]
            p["hot_events"] += s["hot_events"]
            p["foh_capped_h"] += s["foh_capped_h"]
    rows = []
    for st in sorted(by):
        p = by[st]
        p["groups"] = "|".join(sorted(p["groups"]))
        p["max_hsl_mw"] = round(p["max_hsl_mw"], 1)
        p["service_h"] = round(p["service_h"], 2)
        p["foh_capped_h"] = round(p["foh_capped_h"], 2)
        p["rate_per_1000h"] = round(1000.0 * p["ut_events"] / p["service_h"], 4) if p["service_h"] > 0 else None
        rows.append(p)
    return rows
