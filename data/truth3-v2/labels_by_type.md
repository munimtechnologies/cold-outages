# labels_by_type.csv: how it was made

Not machine-written by the job. Counted on 2026-12-27 from `data/truth3-v2/truth3_trips.csv` by grouping rows
on the first two letters of `resource_type` (SC = SCGT90/SCLE90, CC = CCGT90/CCLE90, GS+CL = GSREH/GSSUP/
GSNONR/CLLIG), with `window` E2025+E2026 = event and C2025+C2026 = control, and `label` FAIL or SHUT.
The rows for "all" equal the pre-registered pooled counts in `truth3.json` (event 44/979, control 20/679),
and the three groups add up to them exactly, so no labelled trip falls outside the three groups.
f = fail / (fail + shut). This breakdown is **exploratory**: the plan asked for F by fuel, and the split by
ERCOT resource type was chosen after the job finished, to check whether combined-cycle configuration
resources inflate SHUT (they do not: 93 of 979 labelled event trips are combined-cycle).
Made with AI agents working in the name of MV2 of Munim, Inc. CC BY 4.0.
