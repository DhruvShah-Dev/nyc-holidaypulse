# Phase 7 validation summary

> Superseded availability finding (Phase 8, 2026-11-25): The checks below verified label release at calibration freeze, but did not check that every saved calibration *prediction* existed at its original issue date. Phase 8 found 147 future-fit 2024 station residual rows in each calibration phase and created corrected v2 policy, intervals and alerts without altering these original artifacts. Refer to [the Phase 8 validation summary](PHASE8_VALIDATION_SUMMARY.md) for the corrected status. The original Phase 7 pass remains a record of the narrower checks run then.

Run date: 2026-11-25. Phase 7 used the saved Phase 5/6 baseline and champion predictions. It did not fit a new point model, change the champion policy, build a dashboard, or generate a future operational forecast.

## Input and chronology audit

The eight series, two protocols, seven horizons, unique issue/target/horizon keys, target-date split, and actual/point-forecast alignment were checked against the original `selected_comparison_predictions.parquet`. The frozen Phase 6 champion policy and Phase 5 benchmark hashes are stored in `calibration_policy.json`. Point forecasts, model IDs, model fit dates, and training cutoffs match the saved Phase 6 records exactly. The previously reported 2025 family point WAPE reconciles from those rows.

Residual calibration uses only complete 2024 target labels assumed source-available by the declared cutoff. The 2024 diagnostic cutoff is 2024-10-01 and the fixed 2025 cutoff is 2025-01-01. The diagnostic has 13,552 source-available calibration forecast rows from January–April 2024. The locked 2025 calibration has 35,952 source-available 2024 forecast rows: A spans 366 target dates; B spans 339 distinct target dates across the two sources because late-2024 TLC/MTA labels are not yet eligible. Every saved quantile record's latest label-availability date is at or before its cutoff. The calibrated policy was written before loading 2025 forecast/outcome rows.

## Interval and alert output audit

`forecast_intervals.parquet` has **50,848** rows: 10,304 descriptive 2024 diagnostic forecasts and 40,544 locked 2025 forecasts. It has **50,176** available intervals and **672** missing intervals overall. The 2025 portion has **40,208** available and **336** intentionally missing intervals because their issue dates precede the 2025-01-01 calibration cutoff. Both protocols use U1 series/horizon intervals throughout their available rows; no fallback was required. The 80% and 90% bounds are ordered and nested, lower bounds are nonnegative, and missing bounds stay null. No 2025 lower bound required zero clipping. The 2025 interval availability rate is 99.17%.

`high_demand_thresholds.csv` contains **448** phase/protocol/series/weekday/season rows. Each threshold and reference-row count reproduces from complete, source-available historical targets; no 2025 target enters a threshold. `demand_alerts.parquet` has one row per historical interval row, with unavailable thresholds/alerts kept distinct. Aggregate alert metrics use one shortest-horizon saved forecast per target date; horizon metrics retain the full forecast grid. Matched A/B comparisons use identical actual observations and available interval keys. The paired 90% comparison includes 10,052 forecasts per family across 365 target dates; 400 calendar-week block bootstrap replicates are stored for coverage and paired differences.

## Automated validation

`python src/validate_forecast_reliability.py` **passed**. It checks frozen point values and lineage, champion choice, unique keys, horizon arithmetic, label and source cutoffs, quantile sample counts, nested and missing bounds, exact interval reproduction, metric and alert reconciliation, threshold reproduction, Phase 3 Thanksgiving ±7 flags, matched protocols, and a future-outcome perturbation that leaves earlier diagnostic calibration unchanged. The calibration policy itself is rebuilt from 2024 data and compared exactly with the frozen JSON. The reliability metadata's policy hash also reconciles.

`python -m pytest -q` completed with **84 passed, 0 failed**. Phase 7 tests cover residual-quantile indexing, future-label perturbation, issue-before-cutoff missing bounds, interval nesting, unchanged point predictions, and available/missing denominator counts. The executed `notebooks/06_forecast_uncertainty.ipynb` contains only actual saved predictions and metrics. Generated Parquet/CSV tables remain local; the small policy and metadata JSON files are retained in Git.

## Interpretation limits

The 2024 residual source is the Phase 6 model-selection year; the 2024 diagnostic is descriptive rather than independent validation. The 2025 point-model holdout had already been inspected. The B release dates are assumed scenarios and current source vintages may differ from historical versions. Multiple issue forecasts share target dates, holiday windows are sparse or incomplete, and station high-demand thresholds drift relative to 2025 levels. Empirical residual intervals do not carry a guaranteed coverage claim.
