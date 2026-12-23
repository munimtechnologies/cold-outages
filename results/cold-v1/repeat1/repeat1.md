# repeat-1 results (machine-written)

CEMS through 2026-10-01T09:00:00+00:00 (exclusive). Events covered: E2011, E2014, E2018, E2021, E2022, E2025, E2026.

| pair | units eligible in both | tripped in A (n1) | of them tripped in B | others tripped in B | crude RR | MH RR (by state) | scorable | placebo MH RR |
|---|---|---|---|---|---|---|---|---|
| E2014>E2018 | 1526 | 571 | 303 | 138/955 | 3.6722 | 3.527 | True | 2.7205 |
| E2018>E2021 | 1525 | 450 | 391 | 427/1075 | 2.1875 | 2.2357 | True | 2.309 |
| E2021>E2022 | 1849 | 1090 | 714 | 168/759 | 2.9594 | 2.8624 | True | 3.0215 |
| E2022>E2025 | 2059 | 1067 | 912 | 430/992 | 1.9718 | 2.0061 | True | 2.1684 |
| E2022>E2026 | 2063 | 1063 | 856 | 321/1000 | 2.5086 | 2.5503 | True | 2.6356 |
| E2025>E2026 | 2197 | 1452 | 1137 | 141/745 | 4.1374 | 4.1182 | True | 3.3958 |

Pooled MH RR (plant-bootstrap 95% CI): PRE 2.7055 (2.3948339498978184, 2.9822607574217677); POST 2.618 (2.3618506876049095, 2.879137854241328); EVENT 2.6508 (2.42120499337591, 2.8552172922997054); PLACEBO 2.6906 (2.3694766783400927, 3.0495607186766307)
POST/PRE ratio 95% CI: [0.8602, 1.1184]; share of replicates with POST < PRE: 0.631
Repeaters (tripped in >= 3 events): 1462; permutation null p95 1481, p-value 0.32967032967032966

Predictions: R1=held, R2=held, R3=held, R4=failed, R5=failed
Variant without units that tripped in any control window (2554 excluded): pooled {'PRE': 3.5383, 'POST': 4.9559, 'EVENT': 4.4706}; R1=held, R2=held, R3=failed
