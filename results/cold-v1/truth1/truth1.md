# truth-1 results (machine-written)

ERCOT records: 2599 (0 redacted, 1110 fossil with a county). CEMS ERCOT units: 277; trips Feb 10-20: 340.

| measure | value |
|---|---|
| precision (CEMS trips Feb 14-19 confirmed by ERCOT) | 105 / 140 = 0.75 |
| placebo precision (+/-24 h) | 94 / 230 = 0.4087 |
| recall (eligible ERCOT full outages found) | 152 / 280 = 0.5429 |
| Pearson r, hourly MW curves | 0.8697783020474624 |
| peak MW (CEMS trips / ERCOT fossil records) | 14042.0 / 23998.0 |
| median minutes between ERCOT and CEMS starts | 30 |

Variants: {"precision_tol_1h": {"k": 80, "n": 140, "share": 0.5714}, "precision_tol_6h": {"k": 110, "n": 140, "share": 0.7857}, "precision_no_size_check": {"k": 107, "n": 140, "share": 0.7643}, "placebo_minus_24h": {"k": 49, "n": 140, "share": 0.35}, "placebo_plus_24h": {"k": 45, "n": 90, "share": 0.5}, "recall_tol_1h": {"k": 125, "n": 280, "share": 0.4464}, "recall_tol_6h": {"k": 175, "n": 280, "share": 0.625}, "recall_no_size_check": {"k": 166, "n": 287, "share": 0.5784}, "precision_feb10_to_14": {"k": 65, "n": 200, "share": 0.325}}

By fuel: {"GAS": {"precision": {"k": 100, "n": 135, "share": 0.7407}, "placebo": {"k": 89, "n": 220, "share": 0.4045}}, "COAL": {"precision": {"k": 5, "n": 5, "share": 1.0}, "placebo": {"k": 5, "n": 10, "share": 0.5}}, "OIL": {"precision": {"k": 0, "n": 0, "share": null}, "placebo": {"k": 0, "n": 0, "share": null}}, "UNKNOWN": {"precision": {"k": 0, "n": 0, "share": null}, "placebo": {"k": 0, "n": 0, "share": null}}}

Predictions: V1=held, V2=held, V3=failed, V4=held
