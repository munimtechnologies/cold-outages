# truth-4 plan: which Texas thermal units fail most, from the grid operator's own telemetry

Pre-registration id: truth-4.

Written 2026-12-27 by AI agents working in the name of MV2 of Munim, Inc. (mv2@munimtech.com),
before any SCED operating day was opened for this test. The job that grades it
(`outage/truth4_job.py`) waits until this file is public on `main` before it reads any SCED day.
Code Apache-2.0; text and data CC BY 4.0.

## The question

How often does each thermal generating unit in Texas (coal, gas steam, combined cycle, peakers,
nuclear) fail, and is a unit's failure rate a stable property of that unit? The industry measure
is the forced-outage rate in NERC's GADS database, but GADS unit data are confidential. What is
public are rates **by fuel type** ([Texas RE reliability performance appendices](https://www.texasre.org/Documents/About%20Us/2023%20Reliability%20Performance%20and%20Regional%20Risk%20Assessment%20-%20Appendices.pdf):
EFOR 6.2% to 30.6% across classes; [ERCOT's 2024 ELCC study](https://www.ercot.com/files/docs/2025/02/12/2024ERCOT_ELCC_Study_Final_Report02112025.pdf):
gas 11.0% EFOR, modelled per unit from GADS but published by class; the
[IMM's 2024 State of the Market report](https://www.potomaceconomics.com/wp-content/uploads/2025/06/2024-State-of-the-Market-Report.pdf):
monthly fleet totals of forced and planned outages). We found no public table of failure rates
unit by unit for ERCOT or for any other U.S. grid (searches listed at the end).

ERCOT publishes, 60 days later and without login, every generation resource's **Telemetered
Resource Status** for each SCED run (60-Day SCED Disclosure, NP3-965-ER). The public listing
holds about 1,016 postings, operating days from late January 2024 to late October 2026. truth-3
used it for four storm and control windows; truth-4 uses all of it.

**Wow, if it works:** the first public, unit-by-unit failure table for a major U.S. grid, built
only from the operator's own telemetry, and an answer to whether "lemon" units exist: units
whose failure rate in 2024-25 predicts their failure rate in 2025-26.

## Data

- ERCOT 60-Day SCED Disclosure, report type 13052, file `60d_SCED_Gen_Resource_Data`: columns SCED
  Time Stamp, Repeated Hour Flag, Resource Name, Resource Type, HSL, Telemetered Resource Status,
  Telemetered Net Output. Parsing is truth-3's, copied unchanged (`outage/sced_parse.py`). Days
  already cached by truth-3 (K window and four storm/control windows) are reused from the same
  data volume.
- ERCOT Unplanned Resource Outages Report (NP1-346-ER, report type 22912): forced and maintenance
  outages by named resource, kept only 31 days on ERCOT's page. The job saves every posting it
  finds as a raw zip, without parsing, for the validation step truth-4b below. This archive is
  taken before the plan check because each posting disappears after 31 days; nothing in it is
  read for truth-4.

## Definitions (fixed now; code in `outage/truth4_core.py`)

- **Thermal resource:** Resource Type not starting with WIND, PVGR, SOLAR, HYDRO, PWRSTR, ESR or
  RENEW. Groups: COAL (CL*), GAS_STEAM (GS*), CC (CC*), SC (SC*, simple-cycle peakers), NUC, OTHER.
- **Status class:** ONL = any status starting ON, plus STARTUP, SHUTDOWN, FRRSUP; OUT; EMRSW =
  EMRSWGR (a switchable unit serving another grid: **not** a failure; truth-3 had counted it as
  FAIL, but none of truth-3's FAIL trips is at a switchable plant); EMR = other EMR*; OFF =
  everything else (OFF, OFFNS, blank).
- **Unit:** each non-combined-cycle resource; for combined cycle, all configurations NAME_<digits>
  form one train NAME. At each SCED timestamp a train is ONL if any configuration is ONL, OUT only
  if every configuration is OUT (one CT out while another configuration is available is a derate,
  not counted), EMRSW if any is EMRSW, EMR if all are OUT or EMR, else OFF.
- **Service time:** each snapshot counts until the next one, at most 20 minutes.
- **Leave:** a unit goes from ONL to any other class, with its previous ONL snapshot at most
  60 minutes earlier (longer data gaps are never events; counted as gap_skips).
- **UT event (unavailability trip), the failure count:** a leave after which OUT is telemetered at
  a snapshot at most 60 minutes after the last ONL snapshot, before any return to ONL. This catches
  ON -> OUT and ON -> OFF -> OUT within the hour.
- **Hot:** a UT event whose output at the last ONL snapshot was at least 50% of that snapshot's HSL
  (or of the unit's maximum HSL if that HSL is 0): a trip from load, not a ramp-down.
- **Start:** any change from a non-ONL class to ONL.
- **Rates:** UT per 1,000 service hours; UT per 100 starts; forced-outage hours = OUT time after
  each UT until the first non-OUT snapshot, capped at 168 h per event; EFOR-like = forced-outage
  hours / (forced-outage hours + service hours).
- **Eligible unit:** at least 1,000 service hours over the archive.
- **OUT-as-off flag:** a unit with at least 20 leaves of which at least half are UT events. Such a
  unit most likely telemeters OUT as its ordinary off state. Flagged units are listed but kept out
  of rankings and of Q2 and Q4-Q9.
- **Halves:** H1 = events and service before 2025-06-01 00:00 UTC, H2 = from then on.
  **Seasons** (UTC month of the last ONL snapshot): DJF, JJA, other.

## Predictions (graded once; stated probability that each holds)

| id | prediction | P | why this P |
|---|---|---|---|
| Q1 | at least 95% of operating days from first to last are read | 0.85 | truth-3 read 139 of 139 wanted days; a few postings may be missing or broken |
| Q2 | at least 1,000 UT events at eligible, unflagged units | 0.70 | Fern's 12 days had 41 thermal ON->OUT/EMRSWGR transitions at resource level (truth-3 table); about 1,000 days of ordinary operation at a lower rate |
| Q3 | flagged units are at most 10% of eligible units | 0.50 | truth-3 saw some peakers (e.g. Topaz) go OUT after many runs; unknown how common |
| Q4 | the top 10% of eligible unflagged units by UT count hold at least 40% of UT events | 0.50 | GADS failure counts are heavy-tailed, but service hours differ widely too |
| Q5 | UT per 1,000 service hours, COAL+GAS_STEAM pooled, is at least the CC pooled rate | 0.60 | GADS: coal and old steam units have higher forced-outage frequency than combined cycle |
| Q6 | SC peakers pooled: UT per 100 starts between 0.5 and 5.0 | 0.70 | truth-3: 1.3% of control-window peaker trips and 3.9% in storms were OUT |
| Q7 | pooled UT rate in DJF at least 1.25 times the JJA rate | 0.45 | winter cold drives forced outages (FERC-NERC), but summer heat strains units too, and 2024-26 had no Uri-class storm |
| Q8 | Spearman correlation of units' H1 and H2 UT rates (units with at least 1,000 service h in each half) is at least 0.40 | 0.50 | year-to-year persistence of unit forced-outage rates is real but moderate in the literature |
| Q9 | at least 30% of UT events are hot | 0.50 | SCED snapshots are minutes apart, so some trips are seen only after output fell |

Minimum counts for scoring: Q3 at least 30 eligible units; Q4, Q9 at least 100 UT events; Q5 at
least 10,000 service hours in each pool and 20 events; Q6 at least 500 starts; Q7 at least 30
events in each season; Q8 at least 30 units. Below them a prediction is "not scorable". Brier
score over scorable predictions; a coin scores 0.25.

## Outputs (all published after grading)

`truth4_units.csv` (one row per unit: rates, counts, halves, seasons, flag), `truth4_plants.csv`
(units rolled up to ERCOT station codes, with EIA plant names where truth-3's crosswalk matched),
`truth4_groups.csv`, `truth4_events.csv` (every UT event with times, output and HSL before it,
return time), `truth4.json` and `truth4.md` (coverage, predictions, Brier).

## truth-4b: validation against ERCOT's own forced-outage list (graded later)

The telemetered status says a unit became unavailable, not why. OUT also covers planned work that
starts with a shutdown. NP1-346-ER lists forced and maintenance outages by resource, but ERCOT
keeps each posting only 31 days, so we archive it from now on, in this job and in later ones at
least every 30 days. When SCED covers archived days (operating days from about 2026-11-24, posted
from about 2027-01-23), truth-4b will grade, for thermal units:

- **V1 recall:** of NP1-346-ER outage rows marked forced whose start falls on SCED days we read,
  at least 50% have a UT event at the same resource (or its train) with OUT time within 2 hours of
  the reported start (P 0.50);
- **V2 precision:** of UT events on those days, at least 50% have an NP1-346-ER forced or
  maintenance row at the same resource starting within 2 hours (P 0.50).

Scorable with at least 30 rows or events. Column names will be read from the archived files
before any matching, and recorded in truth-4b's notes.

## Limits known now

OUT is the operator's telemetry, not a cause code: planned outages that begin with a trip-like
shutdown count, and forced outages telemetered as OFF do not. Partial outages (derates) are not
counted. ERCOT resource names are not EIA plant IDs; plant names come only where truth-3's
correlation crosswalk matched. The archive is rolling and starts in 2024, so Uri (2021) and
Elliott (2022) are outside it. The work is done by AI agents working in MV2's name, and no human
expert has checked it.

## Prior work checked (2026-12-27)

Searches: web "ERCOT unit-level forced outage rate by power plant 60-day SCED telemetered resource
status"; web "Texas thermal generators forced outage rates by unit public dataset ERCOT"; web
"Potomac Economics ERCOT state of the market forced outage rates by unit type"; web and GitHub
"unplanned resource outages ERCOT archive github history". Closest: Texas RE appendices and the
ERCOT ELCC study (rates by class only); the IMM report (fleet totals); gridstatus
(`get_60_day_sced_disclosure`, `get_unplanned_resource_outages`: download tools, no rates);
CurrentTech Energy's ERCOT Bid Stack Explorer, which has collected NP1-346-ER postings since
late 2025 for price forecasting, computes no outage rates, and grants no licence to its data (we do
not use it). None publishes a failure rate per unit.
