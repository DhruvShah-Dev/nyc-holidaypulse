# Forecasting problem

**Decision:** anticipate unusually high airport ground-trip volume in the next seven local calendar days, separately by airport and direction.

**Unit:** completed TLC yellow taxi trip record. **Grain:** local service date × airport zone × pickup/drop-off direction. A trip touching both airport zones can appear in two separate directional series; series must not be summed into a unique-trip total. Counts are neither passengers nor airport visitor totals.

**Issue time:** end of local day *t*, after all features up to the established label cutoff are available. Because TLC publishes monthly with roughly two-month lag, a truly operational forecast at current time cannot use yesterday's public TLC label. Phase 2 must either (a) define a publication-lag-aware forecast with a roughly two-month label gap, or (b) explicitly frame seven-day experiments as retrospective forecasting under a hypothetical timely operational feed. The first option is the defensible public-data product; the seven-day horizon refers to the next seven dates after the **issue date**, not the last observed TLC date. Baseline feasibility and utility must be revisited once actual publication dates are logged.

**Secondary candidate:** daily estimated subway entries, `transit_mode='subway'`, summed over hours, payment methods, and fare classes for a single verified station complex ID. `transfers` is a subset of `ridership` and is not added. The initial candidate area is Times Square–42 St; final ID and inclusion require a 2022–2025 stability audit.

**Evaluation:** chronological train 2022–2023, validation 2024, test 2025; rolling forecast origins; MAE, WAPE, RMSE, bias, holiday-window error, peak recall, and interval coverage where applicable. Thresholds for high-demand flags come from the training window only. Verify that every feature was published by the historical issue time. If 2022–2023 yields too few comparable holiday seasons, report the uncertainty and consider earlier TLC years only after schema checks.

**Candidate features:** weekday, holiday dates, fixed/scheduled events, and strictly lagged demand are forecast-safe only when the lagged value was published by issue time. Historical NOAA and BTS actuals support retrospective analysis; operational features require archived weather forecasts or archived schedules with issuance timestamps. Monthly PANYNJ totals are context and possibly lagged seasonal predictors, never a same-day actual forecast feature.
