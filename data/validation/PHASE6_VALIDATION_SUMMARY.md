# Phase 6 validation summary

Run date: 2026-11-25. The Phase 6 pipeline reused the existing Phase 4 features and frozen Phase 5 baseline outputs. It did not download external features, alter baseline artifacts, build a dashboard, or issue an operational future forecast.

## Input and benchmark audit

The eight original series, two distinct availability protocols, seven horizons, full forecast keys, target-date split, and origin/target arithmetic were verified. The Phase 5 policy still has 16 validation-only choices. Recalculated 2025 selected-baseline WAPE matches the published one-decimal-percent values within 0.1 percentage point for every protocol/series. Baseline and champion rows use identical 2025 forecast keys and actual labels. Protocol A/B rows are also matched on the same target/origin/horizon observations.

## Training and frozen selection

The bounded 2024 search executed **72 fits** in **64.8 measured fit seconds** in this environment: 8 pooled ElasticNet, 8 pooled histogram gradient boosting, 24 pooled LightGBM including ablations, and 32 series-specific LightGBM. Validation fit date was 2024-01-01; test fit date was 2025-01-01. A/B validation training rows numbered 40,710/35,670; final-fit rows numbered 61,206/56,166. Every fitted label was complete, within the target-date cap, and source-available by its protocol's fit date. The 2024 policy selected seven advanced station candidates and retained nine frozen baselines; the policy file was written before the new 2025 prediction pass.

The search produced **491,904** validation candidate prediction rows. The locked final models produced **17,738** advanced 2025 prediction rows for selected station series. The final matched comparison has **163,072** rows across baseline/champion and validation/test. Five final fitted model artifacts contain fit date, cutoff, latest available label date, feature schema, scale map, parameters, and training-row counts. All selected comparison predictions are finite, nonnegative, and present for **100%** of eligible forecasts. Comparable-holiday history is genuinely missing on 89.9% of 2024 validation rows; it was not converted to zero.

## Automated checks

`python src/validate_advanced_models.py` **passed**. It checks series/protocol preservation, unique keys, horizon/date arithmetic, split and fit cutoffs, source-release eligibility, partial-label exclusion, prediction finiteness, policy reproduction from validation only, baseline and cross-protocol matching, metrics reconciliation, matched ablation keys, artifact metadata, and published benchmark reconciliation. Phase 3 ±7-day holiday indicators are reused directly for all period metrics. `tests/test_phase6.py` adds feature allowlist, future-label and unpublished-label perturbation, train-only scale/imputation, prediction determinism, and test-independent policy checks.

`python -m pytest -q` completed with **79 passed, 0 failed**. The executed notebook was regenerated after selected LightGBM configuration c1 was included in permutation importance; the saved importance table has 260 feature/candidate rows, including both selected B station LightGBM configurations and c0 diagnostics for families with no selected M3.

The executed `notebooks/05_advanced_forecasting.ipynb` contains actual saved model comparisons, horizon and holiday charts, protocol comparison, ablations, importance, and representative actual-versus-predicted plots. Output tables are under `data/forecasts/advanced/`; the champion and training/tuning metadata JSON files are retained in Git while generated Parquet/CSV and model binaries remain local.

## Interpretation limits

The 2025 baseline holdout was previously inspected in Phase 5. The new comparison follows a predeclared, validation-locked policy but is not blind. TLC month-end +150-day and MTA D+28 release dates are simulated rather than verified historical first-publication vintages. Fixed advanced fit dates differ from the Phase 5 B4 monthly fit schedule. Multiple horizons for one target date are correlated, and missing prior-year comparable-holiday history limits holiday-specific inference.
