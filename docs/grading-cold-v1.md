# Grade sheet: the four pre-registered cold-outages studies (run cold-v1)

Graded 2026-12-23 by MV2 of Munim, Inc. (mv2@munimtech.com). Text CC BY 4.0.

## How this grade was made

- **Run:** one run of all four jobs, on one of MV2's own Linux laptops, from commit
  `38751aa6a640594f63f5cf508df44f099207cdfa`, 2026-12-15 19:59 to 2026-12-16 03:47 UTC. All four test files
  passed and all four jobs exited 0 (`results/cold-v1/logs/summary.json`, `exit_codes.tsv`). Each job checked
  that its scoring core matched the blob hash pinned in its plan before reading data (e.g. `temp1.json`,
  `core_files`; `truth1.json`, `outage1_files`).
- **Two independent grades.** (1) The scoring code's own verdicts (`predictions` in each results JSON).
  (2) A second grade by hand: every threshold was re-read from the published plan text
  (`docs/outage-plan.md`, `docs/truth-plan.md`, `docs/repeat-plan.md`, `docs/temp-plan.md`) and compared with
  the numbers in the results files. Spearman rho for P1 was recomputed by hand from the seven event rows
  (sum of squared rank differences 12, rho = 1 - 72/336 = 0.786).
- **They agree on all 21 predictions.** Nothing was re-run, re-tuned or re-defined after the data were read.
  No plan sets an overall pass mark, so each prediction stands alone, as the plans say.

## Result: 9 of 21 predictions held

| study | plan | held | predictions |
|---|---|---|---|
| truth-1: trip rule vs ERCOT's Uri unit outage list | 2026-11-19 | **3 / 4** | V1, V2, V4 held; V3 failed |
| outage-1: storm-size validation, 7 cold events 2011-2026 | 2026-11-17 | **2 / 5** | P1, P5 held; P2, P3, P4 failed |
| repeat-1: do the same units fail storm after storm? | 2026-11-18 | **3 / 5** | R1, R2, R3 held; R4, R5 failed |
| temp-1: trip hazard by temperature, 2016-2025 | 2026-11-17 | **1 / 7** | H3 held; H1, H2, H4-H7 failed |

### truth-1 (the main validation against an answer key)

| id | rule (plan text) | result | grade |
|---|---|---|---|
| V1 | precision >= 0.70 | 105 / 140 = 0.750 | held |
| V2 | recall >= 0.50 | 152 / 280 = 0.543 | held |
| V3 | precision >= 2 x placebo precision | 0.750 vs 0.409 (94 / 230): ratio 1.84 | **failed** |
| V4 | Pearson r of hourly MW curves >= 0.80 | 0.870 | held |

### outage-1

| id | rule (plan text) | result | grade |
|---|---|---|---|
| P1 (main) | Spearman rho(T, official MW) >= 0.70 over >= 5 events | 0.786 over 7 events | held |
| P2 | T > larger control T in all events, or all but one | 4 of 7 (Uri 27,272 < 42,813; Elliott 82,621 < 84,262; Winter 2026 98,688 < 108,304) | **failed** |
| P3 | median T / official MW in 0.10-0.60 | 0.91 (ratios 0.44, 0.46, 0.71, 0.91, 1.45, 1.78, 4.10) | **failed** |
| P4 | ERCOT T, Winter 2026 > January 2025 | 25,183 < 25,540 MW | **failed** |
| P5 | gas trip rate > coal, Elliott and Winter 2026 | 0.468 > 0.088; 0.473 > 0.154 | held |

### repeat-1

| id | rule (plan text) | result | grade |
|---|---|---|---|
| R1 | MH repeat ratio Elliott > Winter 2026 >= 2.0 | 2.55 | held |
| R2 | MH repeat ratio Uri > Elliott >= 2.0 | 2.86 | held |
| R3 | POST pooled ratio < PRE pooled ratio | 2.62 < 2.71 (POST/PRE 95% CI 0.86-1.12) | held (weak) |
| R4 | EVENT pooled ratio > PLACEBO pooled ratio | 2.65 vs 2.69 | **failed** |
| R5 | units tripping in >= 3 events > permutation p95 | 1,462 vs 1,481 (p = 0.33) | **failed** |

### temp-1

| id | rule (plan text) | result | grade |
|---|---|---|---|
| H1 | gas cold ratio (< -10 C vs 10-20 C) >= 3 | 0.94 (95% CI 0.85-1.03) | **failed** |
| H2 | coal cold ratio >= 1.5 | 0.90 (0.77-1.05) | **failed** |
| H3 | gas cold ratio > coal cold ratio | 0.940 > 0.903 | held (CIs overlap) |
| H4 | gas cold ratio without named-storm hours >= 2 | 0.95 | **failed** |
| H5 | gas cold ratio, true / placebo temperature >= 1.5 | 0.94 / 0.80 = 1.17 | **failed** |
| H6 | gas hot ratio (>= 35 C) > 1 | 0.88 | **failed** |
| H7 | near-freezing < 1.5 and very-cold >= 3 | 0.91 and 0.95 | **failed** |

## What the four grades say together

1. **During a crisis the rule sees real failures; outside one it mostly sees deliberate shutdowns.** In truth-1
   precision is 0.75 in the core of Uri (14-19 Feb) but only 0.33 (65 / 200) in the four days before it.
2. **The storm-size statistic is swamped by ordinary cycling.** outage-1's T is the largest capacity in "trip"
   state at once. In ERCOT, Uri's T (14,048 MW) is lower than both of its ordinary-winter control windows
   (22,200 MW in Feb 2020, 22,792 MW in the second control); for the Uri footprint as a whole, T peaks on
   20 Feb 23:00 UTC, after the crisis. Units shut down for economic reasons stay in "trip" state for days and
   pile up. This is why P2 and P3 failed even though P1 (ranking of storms by size) held.
3. **Repeat failure is not storm-specific.** Units that trip in one storm trip again in the next (R1, R2), but
   the same is true between ordinary weeks (R4 failed): the repeaters are mostly units that cycle often.
4. **No cold signal in the per-running-hour hazard.** Gas peakers (combustion turbines) have a 0.47 cold ratio:
   they run more in cold weather for reasons unrelated to failure, which dilutes the hazard. The gas total
   (0.94) sits above every gas class (CC 0.78, CT 0.47, ST 0.58) because the mix shifts toward peakers in the
   cold, a Simpson's-paradox effect.

**Bottom line:** the EPA-data trip rule is credible as a crisis-hour detector, checked once against an answer
key (truth-1), and not as a general measure of cold sensitivity or chronic weakness. The next test is truth-2
(`docs/truth2-plan.md`), against ERCOT's daily unit outage reports for Elliott, January 2025 and Winter 2026.

## How good were the stated odds? (calibration of the plans' own priors)

Each plan gave a probability for every prediction. Scored against the 21 outcomes:

| measure | value |
|---|---|
| Brier score of the stated probabilities | **0.277** (5.8125 / 21) |
| Brier score of saying 0.5 every time | 0.250 |
| mean stated probability / share that held | 0.545 / 0.429 |
| mean stated probability, predictions that held (9) | 0.533 |
| mean stated probability, predictions that failed (12) | 0.554 |

The stated odds were slightly worse than a coin flip and did not separate the predictions that held from
those that failed. The plans were optimistic about their own hypotheses. Future plans should start from
base rates and give the tests that the data could easily fail (placebos, controls) lower odds.

Made with AI agents working in MV2's name (MV2 of Munim, Inc.). No human expert has checked these results yet.
