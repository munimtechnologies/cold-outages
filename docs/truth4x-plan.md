# truth-4x: is a unit's trip rate its own, or its type's and its plant's?

Analysis plan id: truth-4x.

Written 2026-12-28 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com).
Code Apache-2.0 (`outage/truth4x_core.py`, `outage/truth4x_job.py`); text CC BY 4.0.

**Status, plainly:** this is an exploratory follow-up, not a blind pre-registration. It was
written after truth-4 was graded ([docs/grading-truth4.md](grading-truth4.md)) and after we had
looked at the group totals and at the highest-rate rows of `data/truth4-v2/truth4_units.csv`.
We had not computed any of the four statistics below. The job runs once, from the published
table, after this file is public, and its output is reported as it comes out.

## Why

truth-4's Q8 found that units' UT rates (unavailability trips per service hour) in H1
(2024-01-24 to 2025-05-31) and H2 (2025-06-01 to 2026-10-28) have Spearman 0.73 over 216 units.
That could mean three different things:

1. only **types** differ (peakers trip more per hour than nuclear units, every year);
2. **plants** differ (an operator's practice, site or telemetry habit is shared by its units);
3. **units** differ (some machines are lemons, even next to identical siblings).

Only (2) and (3) would make a unit or plant reliability score worth more than a fuel-type
average, and only (3) answers "is failure a unit property?".

## Set and rates (fixed)

Exactly Q8's set: eligible, unflagged units with at least 1,000 service hours in each half;
rate = `ut_H1 / service_h_H1` and `ut_H2 / service_h_H2` from the published table. The job first
recomputes Q8 from the table and reports "exact" (|difference| < 1e-6, n = 216), "near" (< 1e-3)
or "mismatch" (the table rounds hours to 0.01, so "near" is acceptable).

## Checks (one run, seed 20261228, 10,000 permutations)

- **E1 within-type persistence:** rank each unit's H1 and H2 rate only among units of its own
  group (SC, CC, GAS_STEAM, COAL, NUC, OTHER), turn ranks into percentiles, pool all groups with
  at least 2 units, Pearson correlation of H1 vs H2 percentiles. Holds if at least 0.30
  (scorable with at least 30 units). P = 0.65.
- **E2 type-stratified permutation:** Spearman over all units against a null that shuffles H2
  rates only within groups (keeps each type's rate mix). Holds if one-sided p < 0.01. P = 0.75.
- **E3 within plant-and-type persistence:** as E1 but strata are station code + group (siblings
  of the same type at the same plant), strata of at least 2 units. Holds if at least 0.20
  (scorable with at least 30 units). P = 0.40.
- **E4 plant-and-type-stratified permutation:** as E2 with station + group strata. Holds if
  p < 0.01 (scorable with at least 10 multi-unit strata). P = 0.35.

Also reported, not graded: Spearman H1 vs H2 within each group with at least 10 units, the
permutation null means (how much of 0.73 the strata alone produce) and Brier over E1-E4.

**Reading:** E1+E2 held and E3+E4 failed = persistence is real within types but lives at the
plant level (operator or site); E3+E4 held = sibling units at the same plant differ persistently,
the strongest form of "lemon units". E1+E2 failed = Q8 was mostly the type mix.

## Limits

Same as truth-4: UT events are telemetry, not cause codes (truth-4b will check them against
ERCOT's forced-outage list); counts per unit and half are small, so noise lowers all four
statistics; plants with one unit of a type do not enter E3/E4. Work carried out with AI agents;
no human expert has checked it.
