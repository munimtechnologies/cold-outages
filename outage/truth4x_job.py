# truth-4x job: waits until docs/truth4x-plan.md and the published truth-4 unit table are live on
# main of munimtechnologies/cold-outages, re-checks Q8 from the table, runs E1-E4 once and writes
# truth4x.json / truth4x.md. Written by AI agents working in the name of MV2 of Munim, Inc.
# Licence: Apache-2.0. Standard library only.
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import truth4x_core as c  # noqa: E402

UA = {"User-Agent": "mv2-cold-outages-truth4x/1.0 (MV2 of Munim, Inc.; mv2@munimtech.com)"}
BASE = "https://raw.githubusercontent.com/munimtechnologies/cold-outages/main/"
PLAN_URL = BASE + "docs/truth4x-plan.md"
PLAN_TOKEN = "Analysis plan id: truth-4x."
UNITS_URL = BASE + "data/truth4-v2/truth4_units.csv"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def http_get(url, timeout=120):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def wait_text(url, token, hours, step_s=600):
    deadline = time.time() + hours * 3600
    while True:
        try:
            body = http_get(url).decode("utf-8", "replace")
            if token in body:
                log("live:", url)
                return body
            log("not yet (token missing):", url)
        except Exception as e:  # noqa: BLE001
            log("not yet:", url, e)
        if time.time() > deadline:
            return None
        time.sleep(step_s)


def fmt(v, nd=4):
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return ("%." + str(nd) + "f") % v
    return str(v)


def to_md(res, meta):
    q = res["q8_check"]
    lines = ["# truth-4x results (machine-written)", "",
             "Units file sha256 %s; Q8 re-check: rho %s, n %d (expected %s, %d): %s." % (
                 meta["units_sha256"], fmt(q["rho"], 6), q["n"], fmt(q["expected_rho"], 6),
                 q["expected_n"], q["status"]), "",
             "## Spearman H1 vs H2 by unit type", "", "| group | n | rho |", "|---|---|---|"]
    for g, v in res["per_group"].items():
        lines.append("| %s | %d | %s |" % (g, v["n"], fmt(v["rho"])))
    e2, e4 = res["E2_type_perm"], res["E4_plant_perm"]
    lines += ["", "## Strata checks", "",
              "| check | value | n | detail |", "|---|---|---|---|",
              "| E1 within-type percentile corr | %s | %d | %d types |" % (
                  fmt(res["E1_within_type"]["value"]), res["E1_within_type"]["n"], res["E1_within_type"]["strata"]),
              "| E2 type-stratified permutation | p %s | %d | observed %s, null mean %s (sd %s), %d perms |" % (
                  fmt(e2["p"], 5), e2["n"], fmt(e2["observed"]), fmt(e2["null_mean"]), fmt(e2["null_sd"]), e2["n_perm"]),
              "| E3 within plant-and-type percentile corr | %s | %d | %d plant-type strata |" % (
                  fmt(res["E3_within_plant"]["value"]), res["E3_within_plant"]["n"], res["E3_within_plant"]["strata"]),
              "| E4 plant-and-type-stratified permutation | p %s | %d | observed %s, null mean %s (sd %s), %d multi-unit strata |" % (
                  fmt(e4["p"], 5), e4["units_in_multi"], fmt(e4["observed"]), fmt(e4["null_mean"]), fmt(e4["null_sd"]),
                  e4["strata_multi"]),
              "", "## Grades", "", "| id | value | n | stated P | result |", "|---|---|---|---|---|"]
    for k, v in res["grades"].items():
        res_s = "not scorable" if v["held"] is None else ("held" if v["held"] else "failed")
        lines.append("| %s | %s | %s | %.2f | %s |" % (k, fmt(v["value"], 5), v["n"], v["p_stated"], res_s))
    lines += ["", "Brier %s over %d scorable (coin 0.25)." % (fmt(res["brier"], 3), res["brier_n"]), ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--wait-hours", type=float, default=16.0)
    ap.add_argument("--perms", type=int, default=10000)
    ap.add_argument("--units-file", default="", help="local copy instead of the published table (tests only)")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if a.units_file:
        with open(a.units_file, "rb") as f:
            raw = f.read()
        source = a.units_file
    else:
        if wait_text(PLAN_URL, PLAN_TOKEN, a.wait_hours) is None:
            log("plan not live after", a.wait_hours, "hours; stopping without reading the table")
            return 2
        body = wait_text(UNITS_URL, "service_h_H1", 2.0)
        if body is None:
            log("unit table not live; stopping")
            return 2
        raw = body.encode("utf-8")
        source = UNITS_URL
    sha = hashlib.sha256(raw).hexdigest()
    units = c.load_units(raw.decode("utf-8"))
    log("units read:", len(units), "sha256", sha)
    res = c.analyse(units, n_perm=a.perms)
    meta = {"preregistration": "truth-4x", "plan": "docs/truth4x-plan.md", "units_source": source,
            "units_sha256": sha, "units_rows": len(units), "seed": c.SEED,
            "started_utc": started, "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    res["meta"] = meta
    with open(os.path.join(a.out_dir, "truth4x.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    md = to_md(res, meta)
    with open(os.path.join(a.out_dir, "truth4x.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print(md, flush=True)
    if res["q8_check"]["status"] == "mismatch":
        log("Q8 re-check does not match truth-4; results written but flagged")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
