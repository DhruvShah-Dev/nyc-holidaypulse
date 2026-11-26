# Phase 4 modeling data contract

## Artifacts and grain

| Artifact | Grain | Expected rows |
|---|---|---:|
| `data/features/calendar_features.parquet` | target date | 1,461 |
| `data/features/forecast_origins.parquet` | protocol × series × issue date | 23,280 |
| `data/features/features_recent_data.parquet` | protocol × series × origin × horizon × target date | 81,480 |
| `data/features/features_publication_aware.parquet` | same | 81,480 |

The full key is `(protocol, series_id, forecast_origin, horizon, target_date)`. For each origin/series/protocol, horizons 1–7 target origin through origin+6. Several rows can legitimately carry the same target date because they were issued at different origins. Joining only on target date would multiply records; join on the full key or explicitly select one horizon. The CSV/JSON registry and split manifest are small companion artifacts. Exact physical Parquet column types can be inspected with DuckDB or PyArrow; `feature_registry.csv` identifies predictor versus metadata/label columns.

## Label, splits, and use

`target_value` is a recorded yellow-taxi trip count or estimated station-entry count as stated by `target_unit`. Its source coverage and quality flag are copied from Phase 2. Two 2022-01-01 TLC drop-off rows are partial in each protocol; they are retained with `label_eligible=false` and must be excluded from complete-label fitting/scoring. No null label is converted to zero. The other 2022–2025 dates have a target row, but source row presence is not proof of exhaustive real-world reporting.

The split is assigned by **target date**, never forecast issue date. Train targets end 2023-12-31, validation targets cover 2024, and holdout test targets cover 2025. `model_fitting_cutoff_date` caps candidate training data for a later issue and split. It does not itself make a model ready; later training code must enforce the cutoff, the feature registry, and label eligibility. No model or score exists at Phase 4.

## Nulls and safeguards

Early origins can have no eligible history; then history fields and last-observation date are null. A trailing-window statistic is null unless every date of the window is present and eligible. Historical same-weekday median requires four observations; comparable-holiday median requires at least one prior-year match. `available_observation_count` and `history_age_days` expose the sparse/old information context. `feature_availability_status` describes whether any demand history exists at issue time.

Calendar fields, series identity, horizon, and eligible demand-history fields are candidate predictors. The label, quality flags, split, and fitting cutoff are audit/training metadata. `target_value` appearing in the same Parquet row **does not authorize it as a predictor**. Later code should select only `candidate_predictor=true` columns from `feature_registry.csv`, with any categorical encoding and scaling fitted inside the chronological training fold. Do not use row-wise target normalization from future years.

## Validation

`python src/validate_forecast_features.py` checks keys, arithmetic, split boundaries, partial coverage, history cutoffs, DST offsets, registry classification, and future-data perturbations. `tests/test_phase4.py` provides focused regressions. The run results are in `data/validation/PHASE4_VALIDATION_SUMMARY.md`.
