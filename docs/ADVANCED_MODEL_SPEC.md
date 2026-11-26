# Phase 6 advanced forecasting specification

## Forecast and availability contract

The Phase 4 grid is preserved: issue at 00:00 New York time on T, with horizon 1 targeting T and horizon 7 targeting T+6. Each protocol is trained independently. Protocol A assumes complete daily demand at D+1. Protocol B simulates TLC publication at the latest required source month end plus 150 days and MTA daily publication at D+28. These are scenario assumptions, not recovered first-publication vintages. Features are drawn from the Phase 4 registry and issue-safe origin snapshots. Labels, split fields, quality fields, future actuals, and external observed weather or flight data are not predictors.

## Candidate architecture and preprocessing

M1 is scikit-learn ElasticNet in a pipeline with median imputation, missing indicators, StandardScaler, and regularized regression. The imputer and scaler are fitted on the eligible training slice only. M2 is scikit-learn HistGradientBoostingRegressor with native missing-value routing. It was chosen over RandomForest because histogram training is efficient on the repeated origin/horizon grid and handles missing numeric history. M3 is LightGBM's LGBMRegressor with native missing values, deterministic seed 42, one thread, and column-wise histogram construction. Negative output predictions are clipped to zero, with clip counts recorded in fit metadata.

Airport and station targets are never pooled together. Pooled fits contain four series within one target family and divide each training label by that series' *training-only median*. Predictions are multiplied by the corresponding frozen median. A3/A4 pooled models add stable series one-hot indicators; A0–A2 intentionally omit them. Series-specific M3 fits are compared with pooled M3 on A4. Series-specific A3 identity has no meaning because identity is constant, so that ablation is evaluated only for pooled models. No validation/test label is used to fit the scale.

## Feature groups

- A0: deterministic calendar, annual cycles, and horizon.
- A1: A0 plus fixed holiday flags, signed event distances, ±7 windows, and adjacent-day indicators.
- A2: A1 plus issue-available demand lags, trailing windows, and same-weekday summaries.
- A3: A2 plus registered history age and pooled stable series identity.
- A4: A3 plus historical comparable-holiday median and count. The median is legitimately null on most rows; no zero fill is used.

`available_observation_count` is audit metadata in the Phase 4 registry and is excluded. Source category is held constant within each family. The design matrix contains only registered candidate predictors, plus one-hot encodings derived from the registered `series_id`. The model never sees `target_value`, `forecast_origin`, source-release audit fields, or `target_split` as features.

## Chronological fitting and search

Validation models fit once on 2024-01-01, using 2022–2023 target labels whose assumed availability date is no later than that fit date. Test models fit once on 2025-01-01, using 2022–2024 labels already available by then, after the champion policy is frozen. Rows whose forecast origin is on or after the fit date are excluded from fitting. Training uses all eligible origin/horizon examples, so repeated targets are correlated; performance is measured on the identical grid used by the baseline. This fixed fit schedule differs from the baseline B4 monthly refits. The baseline B4 comparison is operationally conservative in some months and comparability is limited by the schedule difference. B0–B3 are reference rules, so they have no fitted cutoff.

The bounded search has two configurations per model family. M1 searches `(alpha,l1_ratio)` = `(0.001,0.3)` and `(0.01,0.7)`. M2 searches `(max_iter,max_leaf_nodes,learning_rate)` = `(80,15,0.08)` and `(120,31,0.05)`, with fixed L2=1. M3 searches `(n_estimators,num_leaves,max_depth,learning_rate,min_child_samples,reg_lambda)` = `(120,15,-1,0.05,30,2)` and `(180,31,-1,0.05,50,5)`. Hyperparameters, pooling, and ablations are assessed on the chronological 2024 validation block only, with no shuffled folds. A0–A4 use the same 2024 forecast keys and M3 configuration 0. The 72 validation fits and wall times are logged in `validation_search_results.csv`.

## Selection and one locked test

The frozen Phase 5 benchmark is the reference per protocol and series. An advanced candidate must cover at least 95% of the same eligible validation forecasts. WAPE is primary; when candidates are within 0.2 absolute WAPE percentage point, prefer M1, then M2, then M3, then pooled, then WAPE/MAE/candidate ID. The advanced winner replaces the baseline only if it improves validation WAPE by at least 0.5 absolute percentage point. The policy JSON is written before any new 2025 fit or prediction. The final test fit uses the frozen candidate and configuration; 2025 outcomes cannot change selection. The 2025 baseline was already inspected in Phase 5, so this is a frozen-policy comparison on a previously observed holdout, not a blind test.

## Reproduce

From the project root, with Phase 4 feature and Phase 5 baseline files present:

```powershell
python -m pip install -r requirements.txt
python src/tune_advanced_models.py
python src/backtest_advanced.py
python src/evaluate_advanced.py
python src/explain_advanced_models.py
python src/validate_advanced_models.py
python src/build_advanced_notebook.py
python -m pytest -q
```

Generated prediction tables and fitted binaries are local artifacts under `data/forecasts/advanced/` and `models/advanced/`. The small champion and training metadata JSON files are retained. Fitted binary artifacts include feature schema, training-label cutoff, latest available label date, scale map, parameters, and fit date. Permutation importance is measured on a deterministic 2024 validation sample; it describes predictive association, not causation.
