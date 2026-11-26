# Phase 9 validation summary

The export reads Phase 8 reporting facts and validates the five-field forecast key with one-to-one joins. It reconciled 11,688 historical actual rows, 50,848 forecast, interval and planning rows, 19,376 holiday membership rows, 3,040 holiday actual rows, eight series and horizons 1–7. The 50,848 forecast rows comprise 10,304 2024 validation diagnostics and 40,544 2025 test rows. Of the 2025 rows, 147 points are issue-infeasible and 336 intervals have null bounds. Default views exclude issue-infeasible points. Holiday membership remains separate so overlapping windows cannot inflate forecast KPIs.

At 2025 horizon 7, the original Phase 8 rows give:

| Protocol | Family | Rows | WAPE | 90% coverage | Available intervals |
|---|---|---:|---:|---:|---:|
| A | Airport | 1,460 | 10.1020% | 91.3649% | 1,436 |
| A | Station | 1,460 | 6.7437% | 91.3649% | 1,436 |
| B | Airport | 1,460 | 8.6697% | 88.9276% | 1,436 |
| B | Station | 1,460 | 6.4663% | 88.8579% | 1,436 |

The operationally interpretable issue-feasible view changes station point denominators: A station 1,442 rows, WAPE 6.6464%; B station 1,436 rows, WAPE 6.3604%. Airport WAPE and all interval coverage figures remain the same. This difference is disclosed rather than forced to the original reference. Station `coverage_status` is null in the forecast fact by source contract; valid station actuals are included. Taxi rows require `complete` status.

The deterministic forecast JSON contains 50,848 packed rows (20,172,317 bytes); historical JSON 11,688 rows (1,324,711 bytes); holiday JSON 19,376 rows (5,258,485 bytes); series JSON eight rows; and matched baseline-versus-champion summary 448 rows. `metadata.json` includes counts, artifact checksums and frozen source-policy hashes. `build_info.json` alone has a volatile generation timestamp. No raw trip records, credentials or private paths are in the browser snapshots.

The React metric unit suite and desktop/mobile Playwright flows passed. Production Vite build passed. Ten page screenshots were captured and the executive, planner and mobile airport views were visually inspected. The overview chart shows airport trip means by default; target-family results are separate. Incomplete 2025 Christmas and New Year evaluated windows are labeled as such. No future forecasts or public deployment were produced.

Remaining limits: 2025 was previously inspected; assumed source release lags are not verified publication vintages; intervals are empirical and not guaranteed; the browser app uses a roughly 27 MB uncompressed snapshot and a large chart bundle; station-level high-tier and review frequencies may reflect drift. The baseline comparison is a frozen full-period summary and is hidden for holiday or date-range slices.
