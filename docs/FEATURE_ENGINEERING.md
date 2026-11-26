# Phase 4 feature engineering

Run `python src/build_forecast_features.py` from the project root after Phase 2 daily Parquet files exist. The builder reads those files with DuckDB and writes compressed Parquet under `data/features/`. It does not query remote sources, fit a transform, or train a model.

## Known-ahead calendar

`calendar_features.parquet` has one row per target date. It contains year, month, quarter, day of month, Monday=0 weekday, weekend, day of year, ISO week, fixed 365.2425-day annual sine/cosine encodings, November 15–January 7 season, exact Thanksgiving (fourth Thursday of November), Christmas Eve/Day, New Year's Eve/Day, signed days from those dates, ±7-day windows for Thanksgiving/Christmas/New Year, and day-before/day-after flags. These values are deterministic from civil dates. No observed EDA demand index is imported.

## Origin-safe demand history

`forecast_origins.parquet` stores one snapshot per protocol, series, and issue date. `last_available_value` is the most recently **eligible** complete daily target. `lag7_before_last`, `lag14_before_last`, and `lag28_before_last` refer to civil dates 7, 14, or 28 days before that latest eligible date, not 7/14/28 days before the future target. If the exact date is missing or unavailable, the feature is null. `recent_7_*` and `recent_28_*` are mean, median, and sample standard deviation over complete consecutive trailing windows ending at the last eligible date. `previous_complete_week_total` sums that trailing seven-day window.

The horizon-specific table adds `last_available_same_weekday_value`, the latest eligible observation matching the **target** weekday, and `historical_same_weekday_median` across at least four eligible observations of that weekday. `historical_comparable_holiday_median` uses eligible prior-year days with the same nearest major-holiday type and signed relative day within ±7; it remains null when no such history is available. Christmas/New Year overlap is resolved by the nearest anchor, with a stable event order for a tie. These are historical target values filtered by the issue-time policy, not Phase 3 demand indices.

Missing numeric history is retained as Parquet null. `available_observation_count`, `history_status`, `feature_availability_status`, and `history_age_days` expose insufficient history. The first Protocol B TLC issues have no eligible released month, so they are calendar-only. No target normalization or global series-ranking feature is built. Later model scalers, thresholds, or encoders must be fitted within training data only.

## Series identity

Stable IDs are `jfk_pickup`, `jfk_dropoff`, `lga_pickup`, `lga_dropoff`, `mta_225`, `mta_607`, `mta_610`, and `mta_611`. Source/category, airport zone or station complex, direction/entry, area, and target unit remain explicit. Airport rows measure recorded yellow-taxi trips; station rows measure estimated subway entries. They are distinct targets and cannot be pooled without explicit scale handling. No airport totals, station rankings, or contemporaneous cross-series actuals were materialized.

`feature_registry.csv` marks candidate predictors and separates labels/metadata. `target_value`, `target_split`, and coverage/quality flags are carried for offline assembly and audit, never as input features. The label is the currently downloaded historical revision; the actual label vintage at issue time is unknown. The full contract is in [MODELING_DATA_CONTRACT.md](MODELING_DATA_CONTRACT.md), and availability rules are in [FORECAST_ORIGIN_PROTOCOL.md](FORECAST_ORIGIN_PROTOCOL.md).
