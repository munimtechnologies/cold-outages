# truth-2: the outage-1 trip rule against ERCOT's daily unit-level outage record, three events

Pre-registration id: truth-2. Written 2026-12-02 by MV2 (Munim, Inc.), with AI agents working in
his name, before any ERCOT daily report or any CEMS hour for these events was read. Text CC BY 4.0,
code Apache-2.0. Changes after this date are added as dated notes at the end, never edited in.

## Why this check

truth-1 tests the trip rule on one event, Winter Storm Uri, against the only answer key we knew.
`docs/ground-truth-sources.md` records that ERCOT has published a second one since 2022-12-08: the
daily Unplanned Resource Outages Report (NP1-346-ER), one row per resource for every forced or
maintenance outage and derate active on a given day. It covers three outage-1 events in ERCOT:
Winter Storm Elliott (E2022), the January 2025 arctic events (E2025) and Winter 2026 (E2026), the
last two after NERC's cold-weather standard EOP-012 took effect on 2024-10-01.

If the rule's precision holds across three storms five years apart, including the most recent one,
then outage-1's lists are a credible public record of which fossil units failed in each modern Texas
cold snap. The record is also self-reported and known to have gaps (the Reliability Monitor fined
owners for failing to update the Outage Scheduler during Elliott), so trips that EPA's data shows
and the record does not are candidates for outages that were never reported to the grid operator.
That would be the first independent, public, unit-level check of ERCOT's own outage record.

## What we looked at before writing this

See `docs/ground-truth-sources.md` (prior work section, five searches on 2026-12-02). Nobody has
compared CEMS-derived trips with NP1-346-ER, and no study uses it unit by unit for a cold event.

## Data

- CEMS hourly gross load, EIA-860 and the EPA-EIA crosswalk through Catalyst Cooperative's PUDL,
  exactly as in outage-1 (same data key, same files).
- NP1-346-ER daily zips, unmodified, committed under `data/ercot-np1-346-er/<YYYY-MM>/` with a
  NOTICE naming ERCOT, for the months 2022-12, 2023-01, 2023-12, 2024-01, 2024-02, 2025-01,
  2026-01 and 2026-02. Only the job parses them. The columns are those listed in
  ground-truth-sources; the job locates the sheet whose header row starts "Resource Name" and
  records the exact header strings and the distinct Fuel Type and Outage Type values in
  `truth2_diagnostics.json` before any score is computed.

## Definitions (fixed now)

Events and windows, UTC, end exclusive, as in outage-1: E2022 2022-12-21 to 2022-12-27; E2025
2025-01-03 to 2025-01-25; E2026 2026-01-22 to 2026-02-03. Area: ERCOT units by outage-1's area
membership for the event year.

CEMS trips: outage-1's rule, unchanged and run through the same code (`outage_core`): capability
cap is the 95th percentile of positive hourly loads (units under 25 MW dropped); a trip starts at
hour i when load is at least 0.6 cap in hours i-3 and i-2 and at most 0.02 cap in hours i to i+5,
and ends at the first later hour with load at least 0.3 cap. Only trips starting inside the window
count. Each trip has unit u, start hour h_u, cap c_u and fuel class f_u (gas, coal, oil, other).

ERCOT records: all rows of every snapshot whose snapshot day (posting date minus 3 days) lies from
one day before the window start to three days after the window end, deduplicated on (Resource Unit
Code, Actual Outage Start). The end is the latest snapshot's Actual End Date, else its Planned End
Date, else the window end. Central prevailing time becomes UTC. Fuel class comes from Fuel Type:
gas (any text containing "gas", including combined cycle), coal (containing "coal" or "lignite"),
oil (containing "oil" or "diesel"); wind, solar, nuclear, hydro and energy storage are not fossil
and are dropped. A record has start t_r, reduction m_r = Effective MW Reduction Due To Outage,
maximum M_r = Available MW Maximum, available a_r = Available MW During Outage, and outage type.

Eligible full forced outage (recall denominator): fossil, Outage Type text containing "Forced",
M_r at least 25, a_r at most 0.02 M_r, t_r inside the window.

Match: trip and record match when f_u equals f_r, |h_u - t_r| is at most 3 hours, and
0.25 <= m_r / c_u <= 4. Matching is one-to-one and greedy: smallest time difference first, ties by
size ratio closest to 1. Records of any outage type count for precision; only eligible full forced
outages count for recall.

For each event e: precision_e = matched trips / all trips (fossil, cap at least 25 MW, start inside
the window); recall_e = matched eligible records / eligible records.

Placebo precision_e: the same trips matched against the records of the event's control window after
shifting those records' times by the control offset. The control window follows outage-1's rule
(shifts of -364, +364, -728, -1092, +728 days, in that order; first that overlaps no outage-1 event
window) with two added exclusions: it must not overlap ERCOT's Winter Storm Heather period
2024-01-12 to 2024-01-19, and its snapshots must lie between 2022-12-11 and 2026-12-01. Expected
controls: E2022 +364 (late December 2023); E2025 -728 (January 2023); E2026 -728 (late January to
early February 2024). The job records the controls actually used.

Curves: T_e(h) is outage-1's window-hour sum over tripped units of cap minus load. O_e(h) is the sum
of m_r over fossil forced records active at hour h (t_r <= h < end). r_e is their Pearson
correlation over the window hours.

Unmatched large trips: trips with cap at least 100 MW that match no record of any type within
24 hours at size ratio 0.25 to 4. U_e is their share of all large trips in event e.

## Predictions (probabilities are our honest guesses now)

| id | prediction | scorable when | P(holds) |
|---|---|---|---|
| W1 | precision_e is at least 0.60 in each of the three events | each event has at least 30 trips | 0.50 |
| W2 | precision_e is at least twice placebo precision_e in each event (or placebo is 0 and precision is above 0) | W1 scorable | 0.75 |
| W3 | recall_e is at least 0.40 in each event | each event has at least 20 eligible records | 0.45 |
| W4 | r_e is at least 0.70 in each event | both curves vary in each event | 0.55 |
| W5 | U_E2026 is below U_E2022 (fewer unreported large trips after the Elliott enforcement) | each of the two has at least 10 large trips | 0.55 |

Each is scored held, failed or not scorable, and every result is published whatever it is.
W1 is set below truth-1's 0.70 because this record has no location field and documented
under-reporting, both of which lower the measured precision of a correct rule.

## Reported but not predicted

Per-event tables of precision, recall, placebo and r; results with the time tolerance at 1 and 6
hours; matched and unmatched trip lists (unit, plant, EIA id, hour, cap; the record's resource code,
start, reduction, Nature Of Work); the share of matched records whose Nature Of Work mentions
freeze, frozen, ice, cold, weather, fuel or gas; derate-only records; units with an eligible forced
outage in two or all three events, as a descriptive companion to repeat-1 drawn from the record
itself; and the list of unmatched large trips, labelled as candidates for unreported outages, never
as findings of non-compliance.

## Known limits

- The record is submitted by owners and has documented gaps for Elliott; recall and precision are
  measured against it, not against the truth.
- No plant id or county: matching is by fuel, time and size statewide, so coincident trips of
  similar units can be confused. The placebo measures how often that happens by chance.
- CEMS cap and ERCOT's Available MW Maximum are different notions of size; the 0.25 to 4 ratio is
  deliberately loose.
- Private Use Network units are in the record; only those with CEMS monitors are in our trip set.
- Clock conversion errors would shift every record by one hour; the 3-hour tolerance absorbs that,
  and the 1-hour variant will show it.
- The result says nothing about PJM, MISO or SPP.

## How it runs

Job `truth2-v1` (kind compete, python:3.12, 2 GB, 240 minutes, network on for the PUDL download,
data key `pudl-eia860m-20261103`). Core functions in `outage/truth2_core.py` with hand-checked tests
in `outage/test_truth2_core.py`, both written before any data is read and committed before the job
is filed. Outputs `truth2.json`, `truth2.md`, `truth2_matches.csv`, `truth2_diagnostics.json`;
results go to `docs/truth.md` as a second section, with dated notes for anything changed after
this plan. Order: the archives are committed first (they need a person's free ERCOT API account);
the job is filed only after at least one of outage-1, truth-1, temp-1 or repeat-1 has run.

## Forward archive (a possible E2027)

If ERCOT issues a Weather Watch or an Energy Emergency Alert for cold, or FERC or NERC name a winter
event with ERCOT unplanned outages of 10,000 MW or more, we file within 25 days a small job
(`ercot-archive-<event>-v1`, 1 GB, network, 30 minutes) that downloads every file in the key-free
31-day listing and commits the unmodified zips under `data/ercot-np1-346-er/`. That preserves the
answer key before the files expire; the CEMS side follows when PUDL's CEMS release covers the
quarter. The same definitions above then apply to that event as truth-2's fourth case, declared in
a dated note before its CEMS data is read.

## Prior work

As in `docs/ground-truth-sources.md` and `docs/truth-plan.md`. The Uri list (one event, 2021) is the
only unit-level record used in published work (Baker Institute 2022; Enverus/TXOGA 2021; UT Austin
2021 timeline). NP1-346-ER itself has been used only in aggregate (NERC WRA 2025-26 forced-outage
distributions; ERCOT's own Elliott report).

## Dated note, 2026-12-03 (before any NP1-346-ER file or CEMS hour of these events was read)

The core code (`outage/truth2_core.py`, tests in `outage/test_truth2_core.py`) was written today.
Two sources read today, neither of them data, changed how the record is parsed: ERCOT market notice
M-C012723-01 of 2023-01-27 (https://www.ercot.com/services/comm/mkt_notices/M-C012723-01) and the
open gridstatus parser for this report (https://github.com/gridstatus/gridstatus, `ercot.py`,
BSD-3-Clause; read only, nothing copied). The predictions, thresholds, windows and controls are
unchanged.

1. **Look-back.** Until the posting of 2023-01-27 the report described the fourth day before posting,
   not the third. Snapshot day is therefore posting date minus 4 for postings before 2023-01-27 and
   minus 3 from then on. This covers all of E2022's snapshots and most of the E2025 control (January
   2023). On 2023-01-27 ERCOT posted two reports, a last four-day one and a first three-day one; both
   get minus 3, which only matters at the edge of a selection range, and both lie inside the E2025
   control's range (2023-01-05 to 2023-01-31).
2. **Old format.** Before that date postings also listed outages that had ended within the previous
   30 days and some Settlement Only Generator outages, and had one "Return to Service Date" column in
   place of "Planned End Date" and "Actual End Date". Rows that ended before the day before the
   window starts are dropped. This cannot change any score, because such a row starts more than
   24 hours before every trip in the window. Return to Service Date is used as the end when neither
   newer column exists. Settlement Only Generator rows are kept and counted in the diagnostics.
   They are small distributed units, so the 25 MW floor and the 0.25 to 4 size ratio keep them from
   matching most CEMS units.
3. **Header.** gridstatus reads the sheet "Unplanned Resource Outages" with the header on the fifth
   row and one footer row. The code finds the header row by its column names instead of a fixed
   position, records whether it starts with "Resource Name", and skips rows with no start time or
   unit code (the footer).
4. **Fuel and outage types.** Their exact values are still unknown. On top of the plan's substring
   rules, ERCOT resource-category codes map to classes: gas NG, CC, CCGT, CCLE, SCGT, SCLE, GSREH,
   GSNONR, GSSUP, GT, CT; coal COA, LIG, CLLIG, SUB, SUBBIT, BIT; oil DFO, RFO, FO. Outage Type
   counts as forced when it contains "forced" or is FR, FE or FRCD. The job writes every distinct
   value to `truth2_diagnostics.json`. If a fossil fuel or forced type turns out to be missed, the
   fix is published as a dated note next to the result, with the scores both before and after it.
5. **Clock.** The report carries no daylight-saving flag. The hour repeated in November is read as
   daylight time, as gridstatus does. No event or control window is near a clock change.
6. **Two readings made explicit.** "Size ratio closest to 1" means the smallest |ln(m_r / c_u)|;
   remaining ties go by trip order, then record order. For unmatched large trips, "match no record"
   uses the match definition's fuel-class rule with 24 hours and the 0.25 to 4 ratio, and is not
   one-to-one.
