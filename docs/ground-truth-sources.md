# Public unit-level outage records for the seven cold events

Checked 2026-12-02 by MV2 (Munim, Inc.), with AI agents working in his name. Text CC BY 4.0.

## Why this note exists

`docs/truth-plan.md` (2026-11-19) says: "Uri in ERCOT is the only event with a public unit-level
list." That was wrong. Since 2022-12-08 ERCOT has posted a daily, public, unit-by-unit snapshot of
every unplanned outage and derate in its Outage Scheduler. It covers three of the seven outage-1
events inside ERCOT: Winter Storm Elliott (E2022), the January 2025 arctic events (E2025) and
Winter 2026 (E2026). truth-1 and its predictions are unchanged. This note records the correction,
how to get the record, its known weaknesses, and what follows from it (`docs/truth2-plan.md`).

## The record: ERCOT "Unplanned Resource Outages Report" (NP1-346-ER)

- Product page: https://www.ercot.com/mp/data-products/data-product-details?id=NP1-346-ER
  (EMIL id np1-346-er, report type id 22912, first run 2022-12-08, daily, Audience "Public",
  Security Classification "Public", one zip holding one xlsx per day).
- Content, in ERCOT's words: "a snapshot of all unplanned Resource outages (i.e., Forced Outages
  and Maintenance Outages) and derates that were active in the Outage Scheduler at any time on the
  third day before the posting date of this report." It includes Generation Resources in Private
  Use Networks and Energy Storage Resources, excludes retired or not-yet-operating units, and
  "Some smaller operational derates are not required to be reported."
- Columns, as read by an open parser in October 2026 (to be confirmed inside the job from the
  header row that starts "Resource Name"): Resource Unit Code, Resource Name, Fuel Type, Outage
  Type, Available MW Maximum, Available MW During Outage, Effective MW Reduction Due To Outage,
  Actual Outage Start, Planned End Date, Actual End Date, Nature Of Work.
- Predecessor: NP1-345-ER "Unplanned Resource Outages Report - Interim", required by the Public
  Utility Commission of Texas in Project 52266 (orders of 2021-06-30 and 2021-09-29), posted each
  business day from summer 2021 until the permanent report replaced it. Both grew out of the
  post-Uri legislation (Texas SB 3, 2021).

## How to get it

1. Key-free, last 31 days. The listing
   `https://www.ercot.com/misapp/GetReports.do?reportTypeId=22912&reportTitle=Unplanned%20Resource%20Outages%20Report&showHTMLView=&mimicKey`
   shows one zip per day; each downloads from
   `https://www.ercot.com/misdownload/servlets/mirDownload?mimic_duns=000000000&doclookupId=<id>`.
   Verified 2026-12-02 15:30 UTC: 32 files, 2026-11-01 to 2026-12-02, no login; the newest,
   `rpt.00022912.0000000000000000.20261202.050059247.UnplannedResOutage.zip` (doclookupId
   1305602773), holds `UnplannedResOutage_20261202.xlsx`, about 30 KB.
2. History back to 2022-12-08. ERCOT Public API, product np1-346-er, added in release 2025-R4
   (2025-04-24) as a historic-file product with monthly archives. It needs a free ERCOT API
   Explorer account (email, password, subscription key, one-hour id token):
   https://developer.ercot.com/applications/pubapi/user-guide/registration-and-authentication/
   Compete jobs carry no credentials, so the archives are downloaded once by a person and committed
   here unmodified (see terms below) before the job runs.
3. Third-party copies. `CurrentTechEnergy/ERCOT-bid-explorer` stores parsed daily JSON from
   2025-11-30 on, but its derived data is all rights reserved, so we do not use it. gridstatus
   parses the report through the same credentialed API. No Kaggle or Hugging Face mirror was found.

Terms: ERCOT's Terms of Use (https://www.ercot.com/help/terms, clause 5, read 2026-12-02) say the
publicly available contents "may be used, reproduced, and redistributed" provided they are not
modified and all notices are kept, and that raw data from public portions of the site may be used
"in compilations, charts, and analyses" without those notices. So the unmodified daily zips can
be committed to `data/ercot-np1-346-er/` with a NOTICE naming ERCOT, and our derived tables are
published CC BY 4.0. ERCOT provides the data "as is" and does not guarantee analyses built on it.

## Coverage, event by event

| event | window (UTC, end exclusive) | ERCOT | other regions |
|---|---|---|---|
| E2011 Southwest | 2011-02-01 to 2011-02-06 | none public; FERC 2011 report gives counts by cause | none |
| E2014 Polar Vortex | 2014-01-05 to 2014-01-09 | none | none |
| E2018 South Central | 2018-01-15 to 2018-01-18 | none | none |
| E2021 Uri | 2021-02-08 to 2021-02-21 | PUC-ordered list `Unit_Outage_Data_20210312.xlsx` (truth-1) | SPP, MISO: none found |
| E2022 Elliott | 2022-12-21 to 2022-12-27 | NP1-346-ER daily from 2022-12-08 | PJM: company-level non-performance assessments only; MISO, TVA, Duke: none found |
| E2025 January | 2025-01-03 to 2025-01-25 | NP1-346-ER | none found |
| E2026 Fern, Gianna | 2026-01-22 to 2026-02-03 | NP1-346-ER | none found |

"None found" means no public unit-level list turned up in searches on 2026-11-19, 11-24, 11-27,
11-29 and 12-02; FERC and NERC event reports give regional aggregates drawn from confidential GADS
and data requests.

## Weaknesses of the record

- Self-reported. Owners enter outages into the Outage Scheduler themselves. The ERCOT Reliability
  Monitor opened 32 incident reviews in 2023 for "Failure to Update Outage Scheduler (Winter Storm
  Elliott)", and its April 2026 board update lists $195,000 of administrative penalties for that
  category. The Elliott record therefore has documented gaps. A CEMS trip with no matching record
  is a candidate unreported outage, not automatically a false positive of ours.
- Snapshot semantics. An outage that lasts several days appears in every daily snapshot while it
  is active, so records must be deduplicated on (Resource Unit Code, Actual Outage Start).
- Names, not plant ids. Units are ERCOT resource codes with no EIA plant id or county, so matching
  to CEMS uses fuel class, start time and size, not location.
- Times are Central prevailing time; the job converts them to UTC.
- Planned outages are excluded. Derates are included but small ones need not be reported.

## Prior work (searched 2026-12-02)

Searches: "Unplanned Resource Outages Report" ERCOT analysis study; ERCOT "Outage Scheduler"
unit-level Winter Storm Elliott or Fern analysis with CEMS or gross load; ERCOT public API NP1-346-ER
archive; dataset mirrors (GitHub, Kaggle, Hugging Face); arXiv 2026 ERCOT forced outages cold
weather unit-level EOP-012. Closest: ERCOT's "December 2022 Cold Weather Operations Public Report"
(2023-03-27; outages peaked close to 20,000 MW, about 4,500 MW of it cold- or fuel-related; its
unit list came from the Outage Scheduler and owner RFIs, not published unit by unit); NERC's
2025-26 Winter Reliability Assessment, which fits ERCOT forced-outage distributions to Outage
Scheduler history; Mahmud and Dubey, arXiv 2610.04368 (GADS, anonymised to state); the Baker
Institute 2022 working paper and the Enverus/TXOGA 2021 analysis, both on the Uri list only.
Nobody has compared EPA CEMS-derived trips with this daily record, and no published study uses
NP1-346-ER unit by unit for a cold-weather event.

## What follows

- truth-1 runs as pre-registered against the Uri list.
- `docs/truth2-plan.md` pre-registers the same check against NP1-346-ER for E2022, E2025 and
  E2026, with five predictions, before any of the record is read.
- Forward: if a cold-weather event hits ERCOT this winter, the key-free listing keeps each day's
  file for about 31 days. The archive job in truth2-plan saves them before they vanish, so the
  answer key exists before CEMS data for the quarter arrives two to three months later.
