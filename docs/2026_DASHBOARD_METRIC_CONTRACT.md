# 2026 dashboard metric contract

The 2026 page is a **historical simulation**, derived by `python src/export_phase15a1_dashboard.py` from frozen Phase 13 outputs. Its selected forecasts are frozen Track A. Hypothetical Track B and training-weight experiments remain supplementary research and do not enter dashboard scores.

## Population and formulas

- Primary comparison: one selected, scored, issue-feasible horizon-7 row per `(protocol, series_id, target_date)`. Protocol A is `recent_data`; Protocol B is `publication_aware`. The policy fixes target dates and availability assumptions.
- WAPE (%) = `100 × sum(abs(prediction − actual)) / sum(actual)` over the selected source-compatible population. A family WAPE uses summed errors and actuals, never the mean of series WAPEs.
- MAE = `sum(abs(prediction − actual)) / n`; RMSE = `sqrt(sum((prediction − actual)^2) / n)`; signed bias = `sum(prediction − actual) / n`. Taxi metrics are recorded yellow-taxi trips; station metrics are estimated entries.
- Scored count is the number of eligible rows with actual and prediction. Coverage is scored divided by selected rows. Excluded counts include label-ineligible or unavailable observations. The displayed preflight-rejected count is separate.
- Series and monthly views use horizon 7. The horizon view uses all scored rows of each selected horizon; its target-date population differs near boundaries. Matched benchmark results use exact `(protocol, series_id, forecast_origin, horizon, target_date)` keys across horizons 1–7, so they are explicitly full-period comparisons and do not respond to horizon detail.
- The 2025 versus 2026 chart uses the same target family, protocol, and horizon 7, but different target years and quality populations. It is descriptive, not a controlled model change comparison.
- No inherited 2026 prediction interval passed validation. The export contains no interval fields, and the UI shows no 2026 bands or empirical interval coverage.

Taxi eligible observations cover January 1–September 30, 2026. Station eligible observations extend through November 19, 2026, excluding source-quality failures. Currently captured source vintages and assumed historical availability were used; this does not prove any forecast existed at its simulated origin. Protocol B station 225's B4 benchmark uses a later monthly fitting schedule than its saved selected estimator, so the matched WAPE difference does not isolate model quality.

The export records SHA-256 of the frozen evaluation policy, selected prediction Parquet, and matched benchmark Parquet. `tests/test_phase15a1_dashboard_export.py` verifies hashes, primary reconciliation, matched keys and absence of intervals.
