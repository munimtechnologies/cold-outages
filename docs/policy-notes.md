# What public data can and cannot tell us about winter plant failures, and six policy fixes

MV2 of Munim, Inc. · 2026-12-26 · Text CC BY 4.0, code Apache-2.0 · Made with AI agents working in
MV2's name. No human expert has checked it yet.

This note draws policy recommendations from the four pre-registered tests in this repository
(run `cold-v1`, graded 2026-12-23 in [docs/grading-cold-v1.md](grading-cold-v1.md)). It adds no new
measurement. Every number below comes from `results/cold-v1/` or from the official reviews linked
here.

## 1. The question

Since Winter Storm Uri (February 2021), regulators have spent five winters writing cold-weather rules
for generators. Federally that is NERC EOP-012, now version 3: FERC approved it on 2025-09-18 and it
took effect on 2025-10-01. Texas has its own weatherization rule. The official reviews still report
only totals, for example:

| event | official unplanned generator outages (peak) | source |
|---|---|---|
| Uri, Feb 2021 (ERCOT, SPP, MISO South) | 61,305 MW unavailable; 23,418 MW of load shed | FERC-NERC Uri report |
| Elliott, Dec 2022 (Eastern Interconnection) | 90,500 MW | FERC-NERC Elliott report |
| January 2025 arctic events | 71,022 MW | FERC-NERC Winter 2026 review |
| Winter 2026 (Fern and Gianna) | 68,169 MW on 2026-01-26; Texas 19,472 MW (13,990 MW in Jan 2025) | FERC-NERC Winter 2026 review |

The Winter 2026 review counts "more than 3,000 generators" with nearly 17,000 forced outages, derates
or failures to start. The public cannot see which generators those were. Unit-level records sit in
NERC's GADS database, which is confidential under NERC's Rules of Procedure. ERCOT's daily
Unplanned Resource Outages Report (NP1-346-ER) is public but leaves the public listing after about
31 days. So the question was: **can anyone outside the industry check, plant by plant, who failed and
whether the new rules are working, using only public data?**

## 2. What we tested (pre-registered, graded once, 9 of 21 predictions held)

We applied one fixed rule to EPA's public hourly emissions data (CEMS, via Catalyst Cooperative's
PUDL): a fossil unit that was running hard and dropped to zero within an hour counts as a "trip". We
used the rule on seven cold events from 2011 to 2026 and graded it against official records.

| test | what it asked | result |
|---|---|---|
| truth-1 | Do CEMS trips in Uri's core (Feb 14-19, 2021) match ERCOT's unit outage list? | **Yes, mostly.** 105 of 140 matched (precision 0.75); 152 of 280 ERCOT full outages were found (recall 0.54). The hourly MW curves agree with r = 0.87, and the median timing gap is 30 minutes. Placebo dates ±24 h still matched 0.41, so the placebo test failed (1.84x, bar 2x). |
| truth-1 variant | Same rule, four days *before* the crisis (Feb 10-14) | Precision 0.33 (65 of 200) |
| outage-1 | Does CEMS trip capacity track the official outage totals across 7 events? | Event ranking agreed (Spearman 0.79), but trip capacity in ordinary-week control windows was as large as in the storms in 3 of 7 events. |
| repeat-1 | Do units that trip in one storm trip in the next? | Yes, about 2.6 times as often (Mantel-Haenszel), but the ratio is the same in non-storm placebo windows (2.69). After 2021 vs before: ratio of 0.97, 95% CI 0.86-1.12. |
| temp-1 | Is a gas unit's per-running-hour trip hazard higher in cold weather (2016-2025)? | **No detectable cold signal**: gas 0.94 (CI 0.85-1.03), coal 0.90 (CI 0.77-1.05). |
| outage-1 P5 | Among units that were running hard, what share of capacity tripped, gas vs coal? | Elliott: gas 0.47, coal 0.09. Winter 2026: gas 0.47, coal 0.15. |

## 3. What the data say

1. **In the worst hours of a crisis, public data are a credible independent monitor.** Three in four
   EPA-flagged trips in Uri's core were real outages on ERCOT's own list. The flags came about 30
   minutes from ERCOT's recorded start, and the hourly lost-MW curve tracked ERCOT's. This needs no
   cooperation from anyone and works for any U.S. fossil unit of 25 MW or more.
2. **Outside crisis hours, public data cannot tell a failure from a shutdown.** Plants turn off for
   prices, maintenance and dispatch far more often than they freeze. The same rule's precision fell
   from 0.75 to 0.33 one week earlier. Its storm totals were no larger than in ordinary weeks. Its
   "repeat offenders" are mostly units that cycle often.
3. **So the public cannot evaluate the post-2021 reforms at the unit level.** Our before/after
   comparison has a 95% interval from 14% better to 12% worse. That is not evidence the rules failed:
   the measure itself is dominated by ordinary shutdowns. With public data alone, nobody outside the
   industry can say whether a given plant's freeze protection or declared cold-weather constraint held
   up in Fern, Elliott or the next storm.
4. **Gas units need the most attention, with a caveat.** Among units that were running hard, gas lost
   about three to five times the capacity share coal did in both Elliott and Winter 2026. Some of that
   gap may be gas peakers cycling rather than failing (point 2). FERC-NERC's own findings point the
   same way. In Uri, freezing (44.2%) and fuel problems (31.4%) caused three quarters of unplanned
   outages, derates and failures to start; 87% of the fuel problems were natural gas; and gas units
   were 58% of all units with an outage. The Uri report also found that 81% of freeze-related outages
   happened above the unit's stated design temperature, and that protecting four types of plant
   component against freezing could have cut ERCOT's freeze-related outages by 67%. The Winter 2026
   review again calls for better gas-electric coordination.

## 4. Six recommendations

Each one is cheap compared with the cost of one more Uri. Each also makes something measurable that
is not measurable today.

1. **ERCOT and the PUCT: keep the daily unplanned-outage report public permanently, and add EIA plant
   and generator IDs to each row.** The files already exist. Today they leave the public page after
   about 31 days. Without plant IDs, a match at a multi-unit plant can pair a trip with the wrong unit,
   which was our main matching limit. *Measurable then:* every storm's unit-level failures, for anyone,
   indefinitely.
2. **FERC and NERC: after each declared extreme-cold event, publish unit-level, cause-coded forced
   outages (freezing, fuel, mechanical) with a fixed lag, for example 12 months.** ERCOT published
   such a list after Uri, and that list made our truth-1 test possible. The EOP-012-3 order directs
   NERC to report cold-weather data, but the public text summarising it speaks of anonymized data for
   each Regional Entity. Anonymized data cannot show whether a specific unit's approved cold-weather
   constraint or freeze protection worked. *Measurable then:* whether EOP-012-3 reduced repeat
   failures at the same units.
3. **Other grid operators (MISO, PJM, SPP, the Southeast): during a declared Energy Emergency Alert,
   publish a daily list of units on forced outage, as ERCOT already does.** Elliott's 90,500 MW and
   Winter 2026's 49,701 MW in the Eastern Interconnection have no public unit-level record at all.
4. **Regulators and grid watchdogs: treat EPA's hourly data as a crisis-hour monitor, not a scorecard.**
   For the hours of an Energy Emergency Alert, a CEMS-based trip check gives a picture of lost fossil
   capacity that is independent of the operators. It is available once EPA releases the quarter's
   hourly data, without waiting for an inquiry report. Outside such hours, CEMS trip counts must not be read as failure rates: our three
   negative tests show they mostly measure ordinary shutdowns. Anyone publishing "plants that failed"
   from CEMS alone should show a check against an operator record.
5. **Weatherization inspections: link each inspection to the unit's outcome in the next storm, and
   publish the result.** NYISO's pre-winter site checks and TVA's freeze-protection spending (about
   $100M after Elliott; its cold-related outages lasted 45 minutes to 4 hours "rather than days") are
   the clearest wins in the Winter 2026 review. Publishing "inspected, then failed or held" by unit
   would show which measures pay off. Inspections should cover gas units and their fuel supply first.
6. **Evaluate EOP-012-3 against a pre-registered yardstick before the next storm.** FERC directed NERC
   to report on the standard's effectiveness (every two years through 2034, according to industry
   summaries of the order). Fixing the metric in advance (for example, forced-outage MW
   per GW running, at a stated temperature, per unit with and without an approved constraint) would
   keep the evaluation from being tuned to the result. Our own record shows why: our stated odds were
   overconfident (Brier score 0.277 against 0.250 for a coin), and only pre-registration made that
   visible.

## 5. Limits

- Fossil units of 25 MW or more only; wind, solar, nuclear and small units are not in CEMS. In Winter
  2026, ERCOT's unplanned wind outages alone peaked at 12,896 MW, and none of them is visible in CEMS.
- Only one test against an operator record (Uri, ERCOT). A second test (truth-2: Elliott, January 2025
  and Winter 2026 against ERCOT's daily report) is pre-registered and waits for ERCOT's archived files.
- The gas-coal comparison uses the same CEMS rule and inherits its shutdown noise.
- The recommendations are ours. They are not from FERC, NERC, EPA or ERCOT. Regulators may have data
  access that already answers some of these questions privately; the recommendations are about public
  access.
- Older calls to open GADS data exist (comments in FERC docket RM15-25, 2015-2016). This note adds a
  graded measurement of what public data can and cannot replace.

## Sources

- FERC-NERC, Winter 2026 arctic events review (Sept 2026):
  https://www.ferc.gov/sites/default/files/2026-09/26_Winter%20Assessment_0910_0.pdf , as reported by
  Power Engineering (2026-09-16):
  https://www.power-eng.com/business/policy-and-regulation/winter-storms-fern-gianna-tested-the-us-power-grid-2027-could-bring-a-bigger-reliability-challenge/
- FERC-NERC-Regional Entity staff report on the February 2021 cold weather outages (Nov 2021):
  https://www.nerc.com/globalassets/our-work/reports/event-reports/february_2021_cold_weather_report.pdf
  and FERC's release:
  https://www.ferc.gov/news-events/news/final-report-february-2021-freeze-underscores-winterization-recommendations
- FERC-NERC, Winter Storm Elliott inquiry:
  https://www.ferc.gov/sites/default/files/2024-02/24_Winter-Storm_Elliot_0207_UPDATE.pdf
- FERC order approving EOP-012-3 and directing data collection (Docket RD25-7-000, 192 FERC ¶ 61,229):
  https://regulations.justia.com/regulations/fedreg/2025/09/23/2025-18393.html ; standard text:
  https://www.nerc.com/globalassets/standards/approved-standards/eop/eop-012-3.pdf
- ERCOT post-event report, Winter Storm Fern:
  https://www.ercot.com/files/docs/2026/01/28/ERCOT-Post-Event-Report-Winter-Storm-Fern.pdf
- FERC docket RM15-25, proposal on FERC access to NERC's GADS and other databases (2015; final rule 2016):
  https://www.federalregister.gov/documents/2015/09/29/2015-24282/availability-of-certain-north-american-electric-reliability-corporation-databases-to-the-commission
- This repository's results: `results/cold-v1/` and [docs/grading-cold-v1.md](grading-cold-v1.md);
  the Uri article: https://www.munimtech.com/research/epa-hourly-data-vs-ercot-uri-outage-list
