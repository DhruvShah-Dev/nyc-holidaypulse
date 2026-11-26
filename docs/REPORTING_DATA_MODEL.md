# Phase 8 reporting data model

The reporting layer is a compact star schema built from daily targets and the frozen Phase 6 champion forecasts. It contains historical data only. All dates are New York civil dates. A forecast issued at midnight on date T has horizon 1 for T and horizon 7 for T+6. The full forecast key is `(protocol, series_id, forecast_origin, horizon, target_date)`. Join forecast facts on every key field; joining only by target date multiplies rows.

| Table | Grain | Rows | Role |
|---|---|---:|---|
| `dim_date.parquet` | date | 1,461 | Known calendar and fixed holidays |
| `dim_series.parquet` | series ID | 8 | TLC zone/direction or MTA station complex and demand unit |
| `fact_historical_demand.parquet` | series ID × target date | 11,688 | Processed daily actual, coverage and source lineage |
| `fact_historical_forecasts.parquet` | full forecast key | 50,848 | Frozen 2024 diagnostic and 2025 selected champion points |
| `fact_forecast_uncertainty.parquet` | full forecast key | 50,848 | Corrected v2 bounds, availability, sample size, interval hit and width |
| `fact_planning_indicators.parquet` | full forecast key | 50,848 | Origin-eligible reference, index, tier and review status |
| `holiday_forecast_analysis.parquet` | full forecast key × holiday window | 19,376 | Holiday-relative analysis; windows overlap intentionally |
| `holiday_historical_actuals.parquet` | series ID × date × holiday window | 3,040 | All-year holiday actuals, including 2022–2023 history |

`dim_date.date` relates to each fact's `target_date`; `dim_series.series_id` relates to every fact's `series_id`. Forecast, interval and planning facts have a one-to-one relationship on the full key. Holiday membership has a one-to-many relationship to forecasts. Filter each protocol independently. A and B share the same observed target but represent different simulated information sets and sometimes different selected models.

Taxi values are **recorded yellow taxi trips** by airport and pickup/drop-off direction; station values are **estimated subway entries**. Do not sum these units or treat pickup plus drop-off as distinct travelers. The two partial 2022-01-01 airport drop-off rows remain in historical actuals with `coverage_status=partial`; exclude them from complete-history comparisons. The fact retains source partitions and quality flags.

The forecast fact's `point_issue_feasible` isolates 147 early-January 2025 point records whose selected advanced model fit on January 1 after the late-December issue dates. They remain for frozen historical reconciliation, while their intervals are null due to calibration cutoff. The same defect affected 147 2024 validation residual rows per calibration phase; the v2 policy excludes those rows. See [the Phase 8 report](../reports/PHASE8_FORECAST_PLANNING.md).

Use horizon 7 for one-forecast-per-series-and-date business summaries. Use full-grid rows only for explicitly horizon-specific evaluation. Historical interval coverage and errors compare with outcomes and must not appear on future forecast displays. `complete_window` refers to source date coverage; `evaluated_test_window_complete` additionally requires the entire holiday window inside the 2025 test period.
