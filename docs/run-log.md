# Run log

Dated notes on where and how the pre-registered jobs are run. Each note is
committed before the run it describes reads any data. The plans themselves
(`outage-plan.md`, `truth-plan.md`, `temp-plan.md`, `temp-job.md`,
`repeat-plan.md`, `truth2-plan.md`) are not changed by anything here.

## 2026-12-15: the four jobs move to a second machine; nothing has been read yet

**State.** outage-1, truth-1, temp-1 and repeat-1 were filed as sealed
container jobs on 17-19 November 2026. As of 2026-12-15 17:40 UTC none of
them has started: they have been waiting in a shared compute queue behind
other work the whole time. No hourly CEMS data, no ERCOT outage file and no
NOAA temperature file has been read by any of this project's code. There are
no results of any kind yet.

**What changes.** The same four jobs are now also to be run on another of
MV2's machines (a Linux laptop: a Python virtual environment with `numpy`
and `pyarrow`, one job at a time, in the order outage-1, truth-1, repeat-1,
temp-1). The request to start them was filed today, after this note was
written. Nothing about the analysis changes:

- The code is this repository at commit
  `38751aa6a640594f63f5cf508df44f099207cdfa` (2026-12-03), unedited. The blob
  hashes of `outage/outage_core.py`, `outage/outage_job.py` and
  `outage/test_outage_core.py` at that commit are the ones written into
  `truth_job.py` on 19 November (`7e33ee54...`, `a69e02aa...`, `7add4304...`),
  and those of `outage/temp_core.py` and `outage/test_temp_core.py` are the
  ones written into `temp_job.py` on 17 November (`703e1b52...`,
  `2dd23bcd...`).
- The command lines are the registered ones. The only difference is
  `--minutes 30` instead of `240`: that argument is how long a job waits for
  its plan to be public before reading data, and all plans have been public
  for weeks.
- Each job's test file is run first, as registered. A job whose tests fail
  is not run; the failure is reported here.

**Which run is graded.** For each job, the first run to finish is the one
that is graded against its plan, on whichever machine that happens. If the
queued container copy of the same job later runs as well, its output is
published next to the first, and any difference between the two is reported
(the jobs read Catalyst Cooperative's PUDL nightly build as it stands on the
day of the run, so two runs weeks apart can differ in data vintage; each
output records the end of its CEMS coverage).

**Also new today: a daily copy of ERCOT's outage report.**
`outage/ercot_archive.py` saves ERCOT's daily Unplanned Resource Outages
Report (NP1-346-ER) files, unmodified, before ERCOT removes them from its
public page after 31 days. It only downloads; it does not parse or score
anything. Its purpose is that a cold event later this winter can be checked
against ERCOT's own unit-level record under the truth-2 rules. On 2026-12-15
ERCOT's public listing held 32 daily files, posted 2026-11-14 to 2026-12-15,
and ERCOT had issued no cold-weather watch or energy emergency this winter.
The three truth-2 events (December 2022, January 2025, January-February
2026) are older than that listing; their files still have to come from
ERCOT's archive, and truth-2 has not started.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's
name. Text: CC BY 4.0.
