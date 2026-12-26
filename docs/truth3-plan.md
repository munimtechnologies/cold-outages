# truth-3: failure or shutdown? EPA trips checked against ERCOT's own unit status

Pre-registration id: truth-3.

MV2 of Munim, Inc. · written 2026-12-26 · text CC BY 4.0 · made with AI agents working in MV2's
name; no human expert has checked it. Graded once, and every result is published whatever it shows.

## Why

The four cold-v1 tests ([grading-cold-v1.md](grading-cold-v1.md)) found that the outage-1 trip rule
on EPA's hourly data (CEMS) matched Texas's Uri outage list 3 times in 4 in the crisis core (truth-1),
but in ordinary weeks it finds as many "trips" as in storms (outage-1 P2), its repeat ratio is the
same in placebo windows (repeat-1 R4) and its trip hazard shows no cold signal (temp-1). Our
[policy notes](policy-notes.md) read this as: **outside crisis hours, CEMS trips are mostly ordinary
shutdowns, not failures.** That reading has never been checked against a label that separates the two.

ERCOT publishes one. Its 60-Day SCED Disclosure Report (NP3-965-ER, report type 13052) gives, for
every generation resource at the first SCED run of each 15-minute interval, the **Telemetered Resource
Status** together with HSL and Telemetered Net Output. ERCOT's own definitions: `OUT` = off-line and
unavailable; `EMRSWGR` = off-line, available only in an emergency; `OFF`, `OFFNS`, `OFFQS` = off-line
but available; `ON...` statuses = on-line. ERCOT computes system outaged capacity as the HSL sum of
resources in `OUT` or `EMRSWGR`. On 2026-12-26 ERCOT's public listing (no login) held daily postings
from 2024-03-24 to 2026-12-26, i.e. operating days from about 2024-01-24 to 2026-10-27. That covers the
E2025 and E2026 windows of truth-2, but not Elliott (E2022) or Uri.

## What was seen before this plan

- No SCED disclosure file for any operating day before 2026-06 has been opened by MV2's jobs. A schema
  probe (`sced-schema-probe-v1`) opens only the newest posting (operating day about 2026-10-27) to
  confirm column names and status codes. It refuses postings before 2026-06-01 in code.
- CEMS data for these windows were already read by cold-v1: outage-1 reported ERCOT trip capacity
  T = 25,540 MW (January 2025) and 25,183 MW (Winter 2026). The trips are known in aggregate; their
  SCED labels are not.

## Windows (UTC, end exclusive)

- Events, as in truth-2: **E2025** 2025-01-03 to 2025-01-25; **E2026** 2026-01-22 to 2026-02-03.
- Controls: each event window shifted by -28 days: **C2025** 2024-12-06 to 2024-12-28;
  **C2026** 2025-12-25 to 2026-01-06.
- Crosswalk calibration: **K** 2025-10-01 to 2025-12-01 (operating days; no event, no control).

## Data and the trip rule

- CEMS hourly gross load from PUDL, exactly as in outage-1 (`outage/outage_core.py` at commit
  38751aa6a640594f63f5cf508df44f099207cdfa): ERCOT area membership as outage-1 uses for the year,
  cap = 95th percentile of positive load, units with cap < 25 MW dropped, trip at hour i when load >=
  0.6 cap in hours i-3 and i-2 and <= 0.02 cap in hours i to i+5. Only trips starting in a window count.
- SCED: the generation-resource CSV of each daily file whose operating day falls in a window, K, or
  one day either side. Column names are stripped of spaces. SCED Time Stamp is Central prevailing
  time; it becomes UTC through America/Chicago, with fold=1 when Repeated Hour Flag is "Y".
- **Fossil resources:** every Resource Type except those starting with WIND, PVGR, SOLAR, NUC, HYDRO,
  PWRSTR, ESR or RENEW. If the probe shows type codes not anticipated here, the rule is applied as
  written and the list of types seen is published.

## Crosswalk (fixed from K only, before any event or control file is opened)

For each CEMS unit and each fossil SCED resource: hourly CEMS gross load vs the hourly mean of the
resource's Telemetered Net Output (intervals starting in the hour), Pearson r over hours where both
exist. A unit needs at least 200 hours with load > 0 in K. It maps to its best resource if r >= 0.80
and the best r exceeds the best r among resources with a **different station prefix** (text before
the first underscore) by >= 0.05. Several CEMS units may map to one resource (combined-cycle trains).
The crosswalk file is written and published before the event step runs.

## Labels

For a trip of unit u at hour i whose resource is R, read R's statuses in all intervals starting in
[i-1 h, i+3 h):
- **FAIL** if any status is OUT or EMRSWGR;
- else **SHUT** if any status starts with OFF;
- else **OTHER** (R stayed on-line, e.g. one turbine of a train, or rows missing).

F(window set) = FAIL / (FAIL + SHUT), pooled over the trips of the named windows.

## Predictions (odds set from base rates, after cold-v1 was overconfident)

| id | prediction | scorable when | P |
|---|---|---|---|
| X1 | matched CEMS units hold >= 60% of ERCOT CEMS cap (units present in K) | always | 0.55 |
| X2 | F(E2025+E2026) >= 0.50 | >= 30 FAIL+SHUT event trips | 0.30 |
| X3 | F(E2025+E2026) >= 1.5 x F(C2025+C2026) | >= 30 FAIL+SHUT in each | 0.45 |
| X4 | F(C2025+C2026) <= 0.35 (outside storms, most trips are shutdowns) | >= 30 FAIL+SHUT control trips | 0.60 |
| X5 | F(peak days) >= 0.60, where peak days are the 3 UTC days per event window with the largest daily mean of fossil OUT+EMRSWGR HSL summed over all fossil SCED resources (from SCED alone) | >= 20 FAIL+SHUT trips | 0.40 |
| X6 | in each event, Pearson r >= 0.60 between the hourly CEMS trip-MW curve (cap minus load over tripped units, all units) and the hourly mean of fossil OUT+EMRSWGR HSL (all fossil resources) | both curves vary | 0.40 |

X4 is the test of the policy notes' central reading. If X4 fails, that reading was wrong, and the
policy notes get a dated correction.

## Also reported (not graded)

Label counts per window; FAIL share by fuel; trips at unmatched units; the crosswalk with r values;
the 1-hour and 6-hour label-window variants; and for E2026 a unit-level table of ON-to-OUT/EMRSWGR
transitions of **all** resource types (wind, solar, gas, coal, nuclear, storage), each with the HSL
of the interval before, plus the hourly OUT-HSL curve by type. That table is labelled "ERCOT
telemetered status", not "forced outage": OUT also covers planned work, and ERCOT sets HSL of
wind and solar resources in OUT to 0, so their capacity is taken from the interval before.

## Execution

The job waits until this file, containing the line "Pre-registration id: truth-3.", is on
`main` of munimtechnologies/cold-outages before it downloads any file of K, the events or the
controls. It runs in order: tests, crosswalk on K (written to disk), then events and controls.
Any bug fix after the first run is published as a dated note with scores before and after the fix.
