# truth-3 graded: EPA trips vs ERCOT's own unit status (January 2025 and Winter Storm Fern)

Pre-registration id: truth-3 (plan: [truth3-plan.md](truth3-plan.md), on `main` since 2026-12-26). Execution
notes: [truth3-execution-notes.md](truth3-execution-notes.md). Graded once, on 2026-12-27, from run
`truth3-v2`. MV2 of Munim, Inc. · made with AI agents working in MV2's name; no human expert has checked
it. Text CC BY 4.0, code Apache-2.0.

## Result in one paragraph

For EPA-flagged trips at fossil units that match an ERCOT resource, ERCOT's own telemetry marked the
resource **off-line and unavailable** (OUT or EMRSWGR) in **44 of 979** storm-week trips (F = 0.045) and in
**20 of 679** control-week trips (F = 0.029). All the others were telemetered off-line but **available** (OFF*).
Three of six predictions held (X1, X3, X4) and three failed (X2, X5, X6). Brier 0.179 against 0.250 for a coin.
The policy notes' central reading, that outside crisis hours CEMS "trips" are mostly ordinary shutdowns,
passed its test (X4), and the same holds in the two post-Uri storm windows, where ERCOT never
declared an energy emergency.

## Run

- `truth3-v2`, sealed container on the Dell (python 3.12, 2 CPU, 2 GB), 2026-12-27 14:46-15:24 UTC, peak
  0.82 GB. All steps exit 0: offline tests, job, name-check tests, name-check.
- Outage-1 modules read at commit 38751aa (sha256 `3c0730c7...` outage_core.py, `121ca90f...` outage_job.py).
- SCED coverage: 1,016 postings listed; K 63/63 operating days; events and controls 76/76; none missing or
  out of order. Two supplemental postings (Load Resource and ESR files, 3-18 Feb 2026) hold no generation
  CSV and were skipped, as the job is written to do. They are not generation resources.
- Crosswalk written at 14:57:32 UTC, before any event or control file was opened: 334 ERCOT-area CEMS
  units >= 25 MW, 196 matched, 45,296 of 62,688 MW (identical to v1).

## Labels per window (trips at matched units)

| window | FAIL | SHUT | OTHER | unmatched | F = FAIL/(FAIL+SHUT) | F, 1 h | F, 6 h |
|---|---|---|---|---|---|---|---|
| E2025 (3-25 Jan 2025) | 20 | 567 | 152 | 424 | 0.034 | 0.032 | 0.043 |
| E2026 (22 Jan-3 Feb 2026, Fern) | 24 | 368 | 99 | 263 | 0.061 | 0.056 | 0.061 |
| C2025 (6-28 Dec 2024) | 13 | 441 | 164 | 333 | 0.029 | 0.020 | 0.031 |
| C2026 (25 Dec 2025-6 Jan 2026) | 7 | 218 | 87 | 101 | 0.031 | 0.031 | 0.036 |

OTHER = the matched resource stayed on-line (for example one turbine of a train). The 1-hour and 6-hour
label windows (reported, not graded) give the same picture.

## The six predictions

| id | prediction | value | stated P | result | Brier term |
|---|---|---|---|---|---|
| X1 | matched units hold >= 60% of ERCOT CEMS capacity | 0.7226 | 0.55 | **held** | 0.2025 |
| X2 | F(events) >= 0.50 | 0.0449 (n 979) | 0.30 | failed | 0.0900 |
| X3 | F(events) >= 1.5 x F(controls) | 0.0449 vs 1.5 x 0.0295 = 0.0442 | 0.45 | **held** (narrowly) | 0.3025 |
| X4 | F(controls) <= 0.35 | 0.0295 (n 679) | 0.60 | **held** | 0.1600 |
| X5 | F(3 peak-outage days per event) >= 0.60 | 0.0428 (11 of 257) | 0.40 | failed | 0.1600 |
| X6 | r(CEMS trip MW, fossil OUT HSL) >= 0.60 in each event | E2025 0.249, E2026 0.611 | 0.40 | failed | 0.1600 |

Brier = 1.075 / 6 = **0.179** (coin 0.250). Every scorability condition was met (>= 30 labelled trips in
events and controls, >= 20 on peak days, both curves vary). cold-v1 scored 0.277 (overconfident); the odds
set from base rates this time did better than a coin.

**How narrow X3 is:** one fewer FAIL among the event trips (43/978 = 0.0440) would have failed it. The
ratio is 1.53, and a two-proportion chi-square on 44/979 vs 20/679 gives about 2.6 (p about 0.11, computed by
hand, not by the job). X3 counts as held, as written, but it is not by itself evidence of a storm effect.

## Name-check sensitivity (ungraded)

Seven matched units whose ERCOT resource clearly belongs to another plant (list fixed on 2026-12-27 before
any trip label existed: Sam Rayburn CT8/CT9, Bayou Cogen CG801, Magic Valley CTG-1, Channel CTG2, Green Power 2
EPN802, Colorado Bend CT2A) were dropped in `truth3_namecheck.json`:

- X1 share 0.7226 -> **0.7045** (still held).
- 51 trips at those units are dropped, and **every one of them was labelled OTHER**: the wrongly matched
  resource stayed on-line, so the result never counted them as failures or shutdowns. F in all four windows,
  and X2 to X6, are **unchanged** (same held/failed pattern).

So the known crosswalk errors do not move any graded number except X1, and X1 stays above its bar.

## By resource type (exploratory, after the fact)

The plan named one risk: ERCOT models each combined-cycle train as several configuration resources, so a
train switching configuration could show OFF on the matched one and inflate SHUT. Counted from
`truth3_trips.csv` (method in `data/truth3-v2/labels_by_type.md`):

| group | event FAIL/(FAIL+SHUT) | control FAIL/(FAIL+SHUT) |
|---|---|---|
| simple-cycle gas turbines (SC*) | 34/869 = 0.039 | 7/523 = 0.013 |
| combined cycle (CC*) | 5/93 = 0.054 | 9/145 = 0.062 |
| steam gas and coal (GS*, CL*) | 5/17 = 0.29 | 4/11 = 0.36 |

- 869 of the 979 labelled event trips (89%) are **simple-cycle peakers**. The trip rule (running at >= 60% of
  capacity for two hours, then <= 2% for six) also catches a peaker switched off after a peak. Combined-cycle
  configuration effects cannot explain the low F: CC trips are only 93 of 979.
- The small storm-control difference in X3 comes from the peakers: 3.9% vs 1.3% (chi-square about 7.6,
  p about 0.006, hand-computed, exploratory). Combined-cycle F does not rise.
- Large steam and coal units are rare in the trip list (17 storm trips), but when they trip, about 1 in 3 is
  declared unavailable: Martin Lake 2 (22 Jan 2025), Oak Grove 2 (27 Jan 2026), J K Spruce 2 (26 Jan 2026),
  Cedar Bayou 1 and W A Parish 4 (Jan 2025).

## What it means

1. **EPA hourly data are not a failure count outside a declared emergency.** In Winter Storm Uri, 3 in 4
   crisis-core trips matched ERCOT's outage list (truth-1). In the two post-Uri storm windows, which had no
   EEA, about 1 in 22 trips was declared unavailable by the operator. Most of what the trip rule sees there
   is ordinary peaker cycling.
2. **The policy notes stand** (X4 held; no correction to point 3.2). Their first recommendation, keeping
   unit-level status public with plant IDs, is what made this check possible at all.
3. **Fern's own outage curve is visible in EPA data** (X6 r = 0.61 in E2026), but not in January 2025
   (r = 0.25), so the agreement is event-specific.

## Limits

- FAIL is the operator's own telemetered status. A forced outage the operator telemetered as OFF counts as
  SHUT, so F is a lower bound on what an engineer would call a failure. OUT also covers planned work.
- 36% of event trips (687 of 1,917) are at units without a crosswalk match and are left out of F.
- The crosswalk uses output correlation. The name-check shows lockstep combined-cycle plants can be
  mismatched. Those errors affected only OTHER labels here.
- The by-type split and both chi-square values were done after the fact and by hand. They are not graded.
- Texas only, two storm seasons, no EEA in either. A storm with load shed (Uri, Elliott) is no longer in
  ERCOT's public 60-day archive, so it cannot be checked this way.

## Files

`data/truth3-v2/`: truth3.json (graded numbers), truth3.md, truth3_trips.csv (every trip with label),
crosswalk.csv + crosswalk_meta.json, truth3_curves.csv, e2026_status_transitions.csv,
e2026_out_capacity_by_type.csv, truth3_namecheck.json, labels_by_type.csv (+ .md). Code: `outage/truth3_*.py`.
