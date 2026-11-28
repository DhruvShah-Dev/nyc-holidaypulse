# Phase 15A.1 dashboard integration

The four analytical contexts are Historical Demand, 2025 Forecast Evaluation, 2026 Historical Simulation, and Prospective Forecasts. The five detailed analysis views remain available under 2025 Forecast Evaluation. The 2026 page starts by default and uses a separate compact export; its results never enter 2025 metrics. Prospective Forecasts remains an empty state and does not read rehearsals or authorization requests.

## Rebuild reporting export

Run `python src/export_phase15a1_dashboard.py` from the repository root **with the local frozen Phase 13 prediction and matched-benchmark Parquet artifacts present**. Those Parquet files are not part of the Git snapshot. The command also reads the existing 2025 browser forecast snapshot. It writes only `dashboards/app/public/data/simulation_2026.json` after checking the frozen policy and prediction hashes and reconciling four published primary WAPEs. Run `python -m pytest tests/test_phase15a1_dashboard_export.py -q` to verify the export locally; the test skips in a checkout without those Parquet artifacts. The source Parquet, CSV, policies, forecasts and issuance artifacts are read-only to this command.

The simulation page provides family and series WAPE, protocol comparisons, a matched benchmark table, horizon and monthly diagnostics, counts, WAPE, MAE, RMSE, bias, coverage and exclusions. Horizon-7 values reconcile with the Phase 13 report. Track B and weight sensitivity are explicitly supplementary research. The 2026 page has no interval bands.

Historical Demand shows every valid single-series date. With multiple selected series it plots only the mean of available matched dates; unmatched dates are null gaps and their count is disclosed. The 2025 forecast chart uses original validated bounds only for one selected series. Aggregate mean bounds are suppressed, with interval availability counts stated. Taxi and station units remain separate.

2025 filters reset on context navigation. Full-period matched benchmark comparisons display an explanatory empty state under holiday, date-range or issue-feasibility filters. Horizon diagnostics now apply the visible date and holiday filters. Desktop, tablet and mobile screenshots are versioned under `dashboards/screenshots/phase15a1/`.

No owner approval, issuance, publication, deployment, commit or push was performed.
