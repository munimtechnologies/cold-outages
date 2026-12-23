# truth-1 results: the outage-1 trip rule against ERCOT's Winter Storm Uri unit list

Pre-registration: `docs/truth-plan.md` (commit 21bc23b, 2026-11-19). Graded 2026-12-21 exactly as
`outage/truth_core.py` scores it; nothing was re-run or tuned after the data were read.

## Run

- Code: commit `38751aa6a640594f63f5cf508df44f099207cdfa` (2026-12-03). The outage-1 files used by
  `truth_job.py` matched their pinned blob hashes (`results/cold-v1/truth1/truth1.json`, `outage1_files`).
- Machine: one of MV2's own Linux laptops, Python 3.12 venv (numpy, pyarrow); all four test files passed first
  (`results/cold-v1/logs/exit_codes.tsv`). The job ran 2026-12-15 22:06-22:14 UTC, exit code 0.
- This is the first run to finish, so it is the graded run (see `docs/run-log.md`). The same job is still queued
  as a sealed container job; if that copy ever runs, its output will be published next to this one.
- ERCOT file: `Unit_Outage_Data_20210312.xlsx`, sha256
  `dc6b650b12b0a608d3154308a6f52877ddce9871ec59a1546865bbbabf28308c`, 2,599 records, 0 redacted,
  1,110 fossil records with a county. Parsed layout is in `truth1.json` (`ercot_file.layout`).
- CEMS (EPA hourly data via Catalyst Cooperative's PUDL) covers ERCOT through 2026-10-01; 277 CEMS units in
  ERCOT; 340 trips 10-20 Feb 2021.

## Predictions, as graded

| id | prediction | result | graded |
|---|---|---|---|
| V1 | precision >= 0.70 | 105 / 140 = **0.750** | **held** |
| V2 | recall >= 0.50 | 152 / 280 = **0.543** | **held** |
| V3 | precision >= 2 x placebo precision | 0.750 vs 2 x 0.409 = 0.817 (ratio 1.84) | **failed** |
| V4 | Pearson r of hourly MW curves >= 0.80 | **0.870** | **held** |

Three of four held. V3 failed: trips shifted 24 hours earlier or later still matched an ERCOT record 41% of the
time (94 / 230), so a real share of the 75% precision is what chance matching gives in counties where many
units were already out.

## Other numbers the job reported (not graded)

| measure | value |
|---|---|
| peak MW lost, CEMS trips / ERCOT fossil records | 14,042 / 23,998 |
| capacity of confirmed trips | 21,673 MW |
| median minutes between ERCOT and CEMS start | 30 |
| precision with 1 h / 6 h tolerance | 0.571 / 0.786 |
| precision without size check | 0.764 |
| placebo -24 h / +24 h | 0.350 / 0.500 |
| recall with 1 h / 6 h tolerance | 0.446 / 0.625 |
| recall without size check | 0.578 (166 / 287) |
| precision, 10-14 Feb (before the core window) | 0.325 (65 / 200) |
| gas precision / placebo | 0.741 / 0.405 |
| coal precision / placebo | 1.000 (5 / 5) / 0.500 |

## Reading

During the core of the event the rule mostly finds real outages, and the hourly MW it attributes to trips moves
with ERCOT's own fossil outage curve (r = 0.87), at about 58% of its height at the peak (CEMS sees full trips of
units it monitors, not derates or units outside CEMS). Outside the core, precision drops to 0.33: in the days
before the crisis most rule-flagged trips have no ERCOT record. The failed placebo test means unit-level matches
should be read as "consistent with ERCOT's list", not as proof that each trip was a failure. A single event in
one region; it says nothing yet about PJM or MISO.

Files: `results/cold-v1/truth1/` (truth1.json, truth1.md, truth1_trips.csv, truth1_ercot_records.csv,
truth1_curves.csv). ERCOT's records are included as parsed, only so the results can be checked; see `results/NOTICE-ERCOT.md`.

Made with AI agents working in MV2's name (MV2 of Munim, Inc.). No human expert has checked these results yet.
Text CC BY 4.0.
