# MTA holiday-area station continuity

Four candidate complexes were selected by stable `station_complex_id` from [2020–2024](https://data.ny.gov/d/wujg-7c2s) and [beginning 2025](https://data.ny.gov/d/5wq4-mkjj). The [station reference](../data/validation/mta_station_reference.json) preserves sampled names and coordinates from each dataset. The 48 month-specific SoQL requests and response SHA-256 values are in [`mta_queries.json`](../data/validation/mta_queries.json). Each query filters `transit_mode='subway'`, four IDs, and a calendar month, then groups `date_trunc_ymd(transit_timestamp), station_complex_id` and sums `ridership`. A month returns 112–124 rows, below the explicit `$limit=1000`; no pagination was needed. Original API JSON responses are preserved under `data/raw/mta/`.

| ID | Destination proxy | 2024 sampled name | 2025 sampled name | Location finding |
|---|---|---|---|---|
| 225 | Rockefeller Center | 47-50 Sts-Rockefeller Ctr (B,D,F,M) | same | Sample coordinates unchanged |
| 607 | Herald Square | 34 St-Herald Sq (B,D,F,M,N,Q,R,W) | same | Small coordinate shift |
| 610 | Grand Central | Grand Central-42 St (S,4,5,6,7) | Grand Central-42 St (4,5,6,7,S) | Name order and coordinates changed |
| 611 | Times Square | Times Sq-42 St ... /42 St (A,C,E) | Times Sq-42 St/Port Authority Bus Terminal ... | Name and coordinates changed materially |

These are complex-level entry estimates and geographic proxies, not counts of attraction visitors. The same four IDs were present in sampled hours on both sides of the split. The extract has **5,844 station-day rows**: four IDs × 1,461 days, January 2022–December 2025. Each station has zero missing dates, zero duplicate station-date keys, and no negative aggregate. All four have observations on December 31, 2024 and January 1, 2025. This establishes daily aggregate presence, not raw hourly completeness or unchanged methodology.

At the boundary, a raw row pull for ID 611 gave 240 rows on 2024-12-31 and 239 on 2025-01-01. Raw sums (90,131 and 93,214) matched independent server-side aggregates exactly, and no duplicate hour/payment/fare-class keys appeared in those two samples. The [MTA field description](https://data.ny.gov/d/wujg-7c2s) states `transfers` is a subset of `ridership`; it was not added. Fare classes and payment methods were summed once per source row. The two sample days cannot prove absence of duplicates on every day or stable ridership methodology, so Phase 3 should retain station-level checks before causal interpretation.
