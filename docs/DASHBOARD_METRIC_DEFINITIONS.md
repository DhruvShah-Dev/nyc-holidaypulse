# Dashboard metrics

All forecast summaries use the five-field key `protocol, series_id, forecast_origin, horizon, target_date`. Selecting a horizon gives one forecast per series and target date. The default period is 2025 test. Issue-infeasible points are excluded unless the audit toggle is on. The 2024 rows are validation diagnostics.

- WAPE: sum of absolute actual-minus-prediction errors divided by sum of actuals, times 100.
- MAE: mean absolute error; bias: mean(prediction minus actual).
- Forecast coverage: complete actual/prediction rows divided by selected forecast rows.
- Empirical 90% interval coverage: complete actuals inside available corrected lower/upper 90% bounds divided by complete actuals with both bounds.
- Average 90% width: mean upper 90% minus lower 90% among available intervals.
- Demand index: 100 times prediction divided by issue-time comparable median. Tier cutoffs use the saved issue-time empirical percentile: below typical <25%, typical 25–<75%, elevated 75–<90%, unusually high >=90%.
- Review flag: elevated or unusually-high tier and 90% relative interval width at least 25%, with an available interval and feasible point. Precision and recall compare the flag with actual demand above the saved issue-time reference p75.

Airport metrics are recorded yellow-taxi trips. Station metrics are estimated subway entries. Demand totals and absolute errors are not pooled across those units. Summary coverage percentages can be pooled only when their denominator is clear. Nominal intervals are not guaranteed coverage.
