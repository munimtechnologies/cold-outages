# truth-3 execution notes (dated)

Pre-registration id: truth-3 (plan: `docs/truth3-plan.md`). These notes record how the job ran. They change
nothing in the plan, its definitions or its six predictions. Made with AI agents working in the name of
MV2 of Munim, Inc. (mv2@munimtech.com). Text CC BY 4.0, code Apache-2.0.

## 2026-12-27: run truth3-v1 stopped by the host, re-filed unchanged as truth3-v2

- truth3-v1 started 10:20 UTC on the Dell in a sealed container (python 3.12, 2 CPU, 4 GB). All 22 offline
  tests passed. The job confirmed the plan on main and read the outage-1 modules at commit 38751aa (sha256
  `3c0730c7...` for outage_core.py, `121ca90f...` for outage_job.py). It then read 2,107,548 Texas CEMS rows
  (431 units) and all 63 operating days of the calibration window K (1 Oct to 30 Nov 2025, none missing), and wrote
  the crosswalk at 10:32:56 UTC, before any event or control SCED file was opened.
- Crosswalk (machine-written, `data/truth3-v1/crosswalk.csv`): 334 ERCOT-area CEMS units with K capability at least
  25 MW, 196 matched. Matched capability is 45,296 MW of 62,688 MW, so the X1 share is 0.7226.
- The job then read event and control days up to operating day 2025-01-17. It logged nothing after 10:38 UTC
  and the container was stopped at 10:53 UTC (exit 143, SIGTERM). The job itself peaked at 0.63 GB, but the
  host had only 0.6 GB of free memory at 10:37 UTC, so this was a host interruption and not a code fault. No trip was
  labelled and no prediction was computed.
- truth3-v2 runs byte-for-byte the same `truth3_core.py`, `truth3_job.py` and tests (same line counts, copied
  unchanged), on the same data volume, so per-day SCED extracts already read are reused. The memory request
  is lowered from 4 GB to 2 GB (3x the observed peak) so the job can start sooner on a busy host.

## 2026-12-27: name-check sensitivity, fixed before any trip label existed

The plan matches EPA units to ERCOT resources by hourly output correlation alone. We spot-checked the v1
crosswalk by station name. Most matches carry the plant's own ERCOT prefix (for example Martin Lake ->
MLSES, W A Parish -> WAP, Oak Grove -> OGSES, Sand Hill -> SANDHSYD, Midlothian -> MDANP, Limestone -> LEG).
Seven matched units (1,133 MW, 2.5% of matched capability) point to a resource that clearly belongs to another
plant: Sam Rayburn CT8 and CT9 -> Forney (FRNYPP), Bayou Cogen CG801 -> T H Wharton (THW), Magic Valley CTG-1 and
Colorado Bend CT2A -> Wolf Hollow II (WHCCS2), and Channel Energy Center CTG2 and Green Power 2 EPN802 -> KMCHI,
the Kiamichi Energy Facility in Oklahoma. Correlation alone confuses combined-cycle plants that run in lockstep.
Without those seven, the X1 share would be 0.7045 (still above the 0.60 bar).

The list is in `outage/truth3_namecheck_units.csv`. `outage/truth3_namecheck.py` recomputes F and the six
predictions with those units' trips left out and writes `truth3_namecheck.json`. It is an **ungraded
sensitivity**: the graded numbers stay those of `truth3.json`. The list was written while no trip label of
any window existed (v1 stopped before labelling), and other uncertain matches were not added afterwards.
Matches we could not confirm or refute by name (for example Optim Energy Altura -> PSA and LHM, Pasadena
Cogeneration CG-1 -> CAL, Mark One -> BCH, HO Clarke -> PRO) are left as matched.

## 2026-12-27: truth3-v2 finished; graded once

- truth3-v2 ran on the Dell 14:46-15:24 UTC (2 CPU, 2 GB, peak 0.82 GB). Every step exited 0: offline tests,
  job, name-check tests, name-check. No code was changed after v1, so no before/after note is needed.
- The crosswalk was rewritten at 14:57:32 UTC from K, before any event or control file was opened, and is
  identical in counts to v1 (334 units, 196 matched, X1 0.7226).
- SCED coverage: 63/63 K days and 76/76 event and control days. Two supplemental postings for 3-18 Feb 2026
  (Load Resource and ESR files) hold no generation-resource CSV and were skipped. They lie outside the windows'
  generation data.
- In the name-check, all 51 trips at the seven listed units were labelled OTHER, so dropping them changes only X1
  (0.7045). Grading: `docs/grading-truth3.md`; results: `data/truth3-v2/`.
- The publish lane's test step had found 0 tests for files under `outage/` (no `__init__.py`). The code commit
  now adds `outage/__init__.py` (empty) so unittest discovery imports the tests. The tests themselves are unchanged.
