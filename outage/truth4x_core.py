# truth-4x: follow-up checks of truth-4's Q8 persistence result (cold-outages).
# Is a unit's failure rate persistent only because unit TYPES differ (peakers vs nuclear), or
# also within a type, and within the same plant and type ("is failure a unit property?")?
# Written by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com).
# Licence: Apache-2.0. Standard library only.
import csv
import io
import math
import random

Q8_VALUE = 0.7305860216974503   # truth-4 Q8 as machine-scored (data/truth4-v2/truth4.json)
Q8_N = 216
HALF_MIN_H = 1000.0
SEED = 20261228
MIN_GROUP_N = 10

P_STATED = {"E1": 0.65, "E2": 0.75, "E3": 0.40, "E4": 0.35}


def ranks(xs):
    """Average ranks (1-based), ties share the mean rank; same rule as truth4_core.ranks."""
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


def _bool(v):
    return str(v).strip().lower() in ("true", "1", "yes")


def load_units(text):
    """Rows of truth4_units.csv -> dicts with the fields this check needs."""
    out = []
    for row in csv.DictReader(io.StringIO(text)):
        out.append({
            "unit": row["unit"],
            "station": row["station"],
            "group": row["group"],
            "eligible": _bool(row["eligible"]),
            "flag": _bool(row["flag_out_as_off"]),
            "sh1": float(row["service_h_H1"] or 0),
            "sh2": float(row["service_h_H2"] or 0),
            "u1": int(float(row["ut_H1"] or 0)),
            "u2": int(float(row["ut_H2"] or 0)),
        })
    return out


def q8_set(units):
    """The units Q8 used: eligible, not flagged, at least 1,000 service hours in each half."""
    return [u for u in units if u["eligible"] and not u["flag"]
            and u["sh1"] >= HALF_MIN_H and u["sh2"] >= HALF_MIN_H]


def _strata(keys):
    g = {}
    for i, k in enumerate(keys):
        g.setdefault(k, []).append(i)
    return g


def within_corr(r1, r2, keys, min_size=2):
    """Pooled correlation of within-stratum percentile ranks (H1 vs H2).

    Each unit is ranked only against units in its own stratum, so differences BETWEEN strata
    (e.g. peakers fail more per hour than nuclear units) cannot create any correlation.
    Strata smaller than min_size are left out.
    """
    px, py = [], []
    used = 0
    for idx in _strata(keys).values():
        if len(idx) < min_size:
            continue
        used += 1
        a = ranks([r1[i] for i in idx])
        b = ranks([r2[i] for i in idx])
        n = float(len(idx))
        px += [(v - 0.5) / n for v in a]
        py += [(v - 0.5) / n for v in b]
    return {"value": pearson(px, py), "n": len(px), "strata": used}


def stratified_perm(r1, r2, keys, n_perm=10000, seed=SEED):
    """Spearman of H1 vs H2 against a null that shuffles H2 rates only WITHIN strata.

    The null keeps every stratum's mix of rates, so it shows how much correlation the strata
    alone produce. p = (1 + #null >= observed) / (1 + n_perm), one-sided.
    """
    a = ranks(r1)
    b = ranks(r2)
    obs = pearson(a, b)
    groups = _strata(keys)
    multi = [idx for idx in groups.values() if len(idx) > 1]
    rng = random.Random(seed)
    bb = list(b)
    ge = 0
    tot = 0.0
    tot2 = 0.0
    for _ in range(n_perm):
        for idx in multi:
            vals = [b[i] for i in idx]
            rng.shuffle(vals)
            for i, v in zip(idx, vals):
                bb[i] = v
        r = pearson(a, bb)
        tot += r
        tot2 += r * r
        if r >= obs - 1e-12:
            ge += 1
    mean = tot / n_perm
    sd = math.sqrt(max(0.0, tot2 / n_perm - mean * mean))
    return {"observed": obs, "null_mean": mean, "null_sd": sd, "excess": obs - mean,
            "p": (ge + 1) / (n_perm + 1), "n_perm": n_perm, "n": len(r1),
            "strata": len(groups), "strata_multi": len(multi),
            "units_in_multi": sum(len(idx) for idx in multi)}


def grade(res):
    e1, e2, e3, e4 = res["E1_within_type"], res["E2_type_perm"], res["E3_within_plant"], res["E4_plant_perm"]
    g = {
        "E1": {"value": e1["value"], "n": e1["n"],
               "held": (e1["value"] >= 0.30) if (e1["n"] >= 30 and e1["value"] is not None) else None},
        "E2": {"value": e2["p"], "n": e2["n"],
               "held": (e2["p"] < 0.01) if e2["n_perm"] >= 1000 else None},
        "E3": {"value": e3["value"], "n": e3["n"],
               "held": (e3["value"] >= 0.20) if (e3["n"] >= 30 and e3["value"] is not None) else None},
        "E4": {"value": e4["p"], "n": e4["units_in_multi"],
               "held": (e4["p"] < 0.01) if (e4["n_perm"] >= 1000 and e4["strata_multi"] >= 10) else None},
    }
    for k, v in g.items():
        v["p_stated"] = P_STATED[k]
    xs = [(v["p_stated"] - (1.0 if v["held"] else 0.0)) ** 2 for v in g.values() if v["held"] is not None]
    return g, (sum(xs) / len(xs) if xs else None), len(xs)


def analyse(units, n_perm=10000, seed=SEED, expect_rho=Q8_VALUE, expect_n=Q8_N):
    s = q8_set(units)
    r1 = [u["u1"] / u["sh1"] for u in s]
    r2 = [u["u2"] / u["sh2"] for u in s]
    groups = [u["group"] for u in s]
    plant_type = [u["station"] + "|" + u["group"] for u in s]
    rho = spearman(r1, r2) if len(s) >= 3 else None
    diff = abs(rho - expect_rho) if rho is not None else None
    if len(s) == expect_n and diff is not None and diff < 1e-6:
        status = "exact"
    elif len(s) == expect_n and diff is not None and diff < 1e-3:
        status = "near"
    else:
        status = "mismatch"
    per_group = {}
    for g, idx in sorted(_strata(groups).items()):
        rho_g = spearman([r1[i] for i in idx], [r2[i] for i in idx]) if len(idx) >= MIN_GROUP_N else None
        per_group[g] = {"n": len(idx), "rho": rho_g}
    res = {
        "q8_check": {"rho": rho, "n": len(s), "expected_rho": expect_rho, "expected_n": expect_n,
                     "abs_diff": diff, "status": status},
        "per_group": per_group,
        "E1_within_type": within_corr(r1, r2, groups),
        "E2_type_perm": stratified_perm(r1, r2, groups, n_perm, seed),
        "E3_within_plant": within_corr(r1, r2, plant_type),
        "E4_plant_perm": stratified_perm(r1, r2, plant_type, n_perm, seed + 1),
    }
    g, b, bn = grade(res)
    res["grades"] = g
    res["brier"] = b
    res["brier_n"] = bn
    res["coin_brier"] = 0.25
    return res
