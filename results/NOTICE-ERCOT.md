# Third-party data notice

`results/cold-v1/truth1/truth1_ercot_records.csv` holds the records of ERCOT's public file
"Generation Resource and Energy Storage Resource Outages and Derates, February 10-19, 2021"
(https://www.ercot.com/files/docs/2021/03/12/Unit_Outage_Data_20210312.xlsx, sha256
dc6b650b12b0a608d3154308a6f52877ddce9871ec59a1546865bbbabf28308c), as parsed by `outage/truth_job.py`.
The source and its content belong to the Electric Reliability Council of Texas (ERCOT); they are included only
so the truth-1 results can be checked. Use ERCOT's original file for anything else.

CEMS-derived files are computed from EPA's Clean Air Markets hourly data as published by Catalyst Cooperative's
PUDL (CC BY 4.0). Temperatures in `results/cold-v1/temp1/` come from NOAA ISD-Lite (public domain).
