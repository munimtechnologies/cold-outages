# truth-4 graded: unavailability trips of every ERCOT thermal unit, 2024-01 to 2026-10

Graded once on 2026-12-28 by AI agents working in the name of MV2 of Munim, Inc.
(mv2@munimtech.com), exactly as machine-scored by the job. Plan: [docs/truth4-plan.md](truth4-plan.md)
(Pre-registration id: truth-4, public on `main` since 2026-12-27, commit d6fc1b6, before any SCED
day was opened for it). No human expert has checked this work. Text and data CC BY 4.0; code Apache-2.0.

## Run

- Job `truth4-v2` (sealed container, python:3.12, 1 CPU, peak 0.44 GB), 2026-12-28 08:24 to
  12:00 UTC. 23 offline tests passed first. Code: `outage/truth4_job.py`, `outage/truth4_core.py`,
  `outage/sced_parse.py` (as run; the only change from the published truth4-v1 code is an
  atomically written day-file cache index that is rebuilt if unreadable).
- `truth4-v1` was stopped from outside (its host's Linux VM went down) at operating day 425 of
  1,009 and wrote no results. v2 re-read every day from the start in date order, reusing the
  day files v1 had cached (cache index: 517 entries). Same rules and parsing.
- Data: ERCOT 60-Day SCED Disclosure (NP3-965-ER, report type 13052): 1,016 postings listed,
  1,009 operating days wanted (2024-01-24 to 2026-10-28), **1,009 read, 0 missing, 0 errors**.
- NP1-346-ER (Unplanned Resource Outages Report): 31 postings archived raw for truth-4b
  (2026-11-27 to 2026-12-27); not read for truth-4.

## Counts

399 thermal units (combined-cycle configurations merged into trains); 338 eligible (at least
1,000 service hours); 50 eligible units flagged "OUT used as ordinary off" (at least 20 leaves,
at least half of them UT events) and kept out of the rates; **288 rated units, 4,862 UT events.**

| group | rated units | service h | UT events | UT per 1,000 service h | UT per 100 starts | hot UT |
|---|---|---|---|---|---|---|
| SC (peakers) | 151 | 1,028,316 | 2,494 | 2.43 | 3.88 | 1,196 |
| CC | 56 | 975,562 | 1,066 | 1.09 | 11.63 | 386 |
| GAS_STEAM | 31 | 245,609 | 549 | 2.24 | 13.23 | 108 |
| COAL | 12 | 197,679 | 123 | 0.62 | 64.40 | 22 |
| NUC | 8 | 177,028 | 54 | 0.31 | 73.97 | 11 |
| OTHER | 30 | 153,182 | 576 | 3.76 | 2.20 | 150 |

Source: `data/truth4-v2/truth4_groups.csv` and `truth4.json`.

## Grades

| id | prediction | value | stated P | result |
|---|---|---|---|---|
| Q1 | at least 95% of operating days read | 1.000 (1,009 of 1,009) | 0.85 | **held** |
| Q2 | at least 1,000 UT events at eligible, unflagged units | 4,862 (288 units) | 0.70 | **held** |
| Q3 | flagged units at most 10% of eligible | 0.148 (50 of 338) | 0.50 | **failed** |
| Q4 | top 10% of units by UT count hold at least 40% of UT | 0.296 (top 29 of 288) | 0.50 | **failed** |
| Q5 | COAL+GAS_STEAM rate at least the CC rate | 1.516 vs 1.093 per 1,000 h | 0.60 | **held** |
| Q6 | SC peakers: UT per 100 starts in [0.5, 5.0] | 3.88 (64,247 starts) | 0.70 | **held** |
| Q7 | DJF rate at least 1.25 x JJA rate | 1.726 vs 1.269 (ratio 1.36) | 0.45 | **held** |
| Q8 | Spearman of H1 vs H2 unit rates at least 0.40 | **0.731** (216 units) | 0.50 | **held** |
| Q9 | at least 30% of UT events hot | 0.385 (1,873 of 4,862) | 0.50 | **held** |

**7 of 9 held. Brier 0.185 over 9 scorable predictions (a coin scores 0.250).**
Brier = (0.0225 + 0.09 + 0.25 + 0.25 + 0.16 + 0.09 + 0.3025 + 0.25 + 0.25) / 9 = 1.665 / 9.

## What it shows, and what it does not

- **A unit's trip rate in Jan 2024 - May 2025 predicts its rate in Jun 2025 - Oct 2026 (Q8,
  Spearman 0.73).** This was the "lemon units" question. Part of this correlation must come from
  unit *types* (peakers trip far more per service hour than nuclear units) and from *plants*
  (high-rate units cluster at a few stations: all four Braunig peakers run 10 to 17 UT per 1,000
  service hours over the whole period, while the eight similar 51 MW Mark One (BCH) peakers run
  0.7 to 6.8). Whether rates persist within a type and within the same plant is not graded here; it is
  the follow-up analysis [docs/truth4x-plan.md](truth4x-plan.md), written after this grading.
- **Failures are less concentrated than predicted (Q4 failed):** the top decile of units by count
  holds 29.6% of UT events, not 40%.
- **Q3 failed (14.8% flagged):** every unit at several large steam stations (for example Martin
  Lake, Limestone, Oak Grove, J K Spruce, Coleto Creek, San Miguel, Cedar Bayou) telemeters OUT
  at at least half of its leaves, i.e. apparently as its ordinary off state. They are listed but
  unrated. So the COAL rate rests on 12 units at five ERCOT station codes (FPPYD1 and FPPYD2 =
  Fayette, SCES, TNP = Major Oak, WAP = W A Parish), and **Q5 held because of gas steam units**: COAL alone (0.62 per
  1,000 h) is below CC (1.09); GAS_STEAM is 2.24.
- Winter (DJF) trips are 1.36 times the summer (JJA) rate per service hour, with no Uri-class
  storm in the window (Fern, Jan 2026, is included).
- 38.5% of UT events start from at least half of the unit's HSL (trips from load).

## Limits

A UT event is the operator's telemetry (ONL followed by OUT within an hour), not a cause code:
planned outages that begin like a trip are counted, and forced outages telemetered as OFF are not.
Units just below the OUT-as-off threshold may partly reflect telemetry practice rather than
failure; truth-4b (pre-registered in the plan) will check UT events against ERCOT's own
forced-outage list once SCED covers the archived NP1-346-ER days (first possible early 2027).
Derates are not counted. ERCOT resource codes are not EIA plant IDs; plant names exist only for
the 76 stations truth-3's crosswalk matched. Uri (2021) and Elliott (2022) are outside the public
archive. The work was carried out with AI agents, and no human expert has checked it.

## Files

`data/truth4-v2/`: `truth4_units.csv` (399 units: counts, rates, halves, seasons, flag),
`truth4_plants.csv` (145 ERCOT station codes), `truth4_groups.csv`, `truth4_events.csv` (6,957 UT
events at all units, including flagged and ineligible ones, with times, output and HSL before,
return time), `truth4.json`, `truth4.md`,
`np1_archive.json`.
