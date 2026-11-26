# Phase 5 validation summary

Run date: 2026-11-25. The backtest used the existing Phase 4 feature tables and Phase 2 daily targets. No external data was downloaded, and no advanced model, dashboard, or live forecast was built.

## Input audit

The Phase 4 Parquet files match the documented schemas: 1,461 calendar rows (31 columns), 23,280 origin snapshots (22 columns), and 81,480 feature rows per protocol (76 columns). Actual feature samples confirmed eight series, horizons 1–7, target-date alignment, explicit history/coverage status, 2024/2025 target splits, and the two retained partial TLC labels from 2022-01-01. `python src/validate_forecast_features.py` passed before baseline development. No input discrepancy was found.

## Executed baseline run

`python src/backtest_baselines.py` completed with **407,680 prediction rows**: 204,960 candidate validation rows and 202,720 candidate test rows across five models and two protocols. Every eligible 2024/2025 row received a finite nonnegative prediction: **100% coverage, zero missing predictions** for each model/protocol/split. The 16 benchmark choices were selected on 2024 validation only, on 2,562 common eligible forecasts per protocol/series, with the locked JSON written before test predictions were constructed. The selected policy was evaluated on 2,534 test forecasts per protocol/series. B4 recorded zero clipped negative predictions. The prediction table retains reference dates, assumed release dates, fit dates, maximum training-label dates, training-row counts, label coverage, and source policy.

## Automated checks

`python src/validate_baselines.py` passed assertions for eight series, unique keys, horizon arithmetic, actual-label reconciliation, target-year split boundaries, full source-policy eligibility of every B0/B1/B3 single reference, B1 weekday alignment, B3 deterministic prior-year holiday matching, B4 monthly fit and training cutoffs, null/coverage behavior, metric recomputation, holiday-period counts, matched A/B comparison counts, and exact reproduction of the validation-only selected benchmark JSON. Future observations were perturbed for both protocols: B0–B3 predictions and B4 fits at a prior issue were unchanged. A pre-issue TLC observation still unpublished at the simulated fit date was also perturbed; the publication-aware Ridge fit and predictions were unchanged.

`python -m pytest -q` completed with **74 passed, 0 failed** (70 earlier tests plus four Phase 5 tests). `python src/build_baseline_notebook.py` executed all eight notebook cells and saved `notebooks/04_baseline_forecasting.ipynb` with actual results and charts. A second `backtest_baselines.py` run produced **16/16 byte-identical** generated Parquet/CSV/JSON outputs by SHA-256 comparison.

## Environment issue resolved

The first attempted backtest failed before predictions because the installed scikit-learn 1.2.1 binary was incompatible with NumPy 2.4.3. The environment was updated to scikit-learn 1.9.1 and `requirements.txt` now specifies `scikit-learn>=1.6,<2`. The complete backtest, notebook, validator, test suite, and repeatability run then passed. This was a local dependency mismatch, not a source-data or modeling-result exception.

## Interpretation limits

Protocol A assumes a hypothetical timely daily feed. Protocol B's TLC month-end +150-day and MTA D+28 availability dates are simulations rather than verified historical first-publication records. Current downloaded target revisions may not equal historical file vintages. The 2025 holdout was used once to evaluate the already locked 2024-selected policy; retrospective comparisons of unselected 2025 models in the report are diagnostic and do not change that policy. Repeated forecasts of a target date across horizons are correlated. Holiday ±7 slices may overlap and be clipped at split/data boundaries.
