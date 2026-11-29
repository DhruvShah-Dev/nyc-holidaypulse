# NYC HolidayPulse: forecasting historical holiday transportation demand

**Independent portfolio case study · 25 November 2026 · Evidence: 2022–2025**

## A. Executive summary

NYC HolidayPulse tests whether public transportation data can support a seven-day planning view of four airport yellow-taxi trip flows and four subway station-entry series. It combines official TLC and MTA records, explicit source-availability scenarios, validation-locked baselines and advanced models, corrected empirical intervals, and a retrospective dashboard. On 2025 horizon-7, issue-feasible Protocol B forecasts, WAPE was **8.67% for airport trips** and **6.36% for station entries**. These are historical scores on distinct units, not a live service or guarantee. The station 90% interval covered **1,276 of 1,436** eligible observations (88.86%). [Metric definitions and calculations](PORTFOLIO_METRICS.json)

## B. Business context

Holiday travel changes the timing of trips and station entries. A planner may need separate views of airport pickup and drop-off flows, nearby station entries, and uncertainty before discussing staffing or service plans. This project measures historical demand and retrospective forecast quality; it does not measure operational savings or capacity outcomes.

## C. Research questions

How do airport directions differ near holidays? Do station complexes near major destinations have different profiles? How do simple seasonal references compare with learned models? How often do forecast intervals contain the observed count? What changes when recently observed demand is assumed unavailable at the issue date?

## D. Data sources and coverage

The final targets use [NYC TLC monthly yellow-taxi trip Parquet](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) for JFK zone 132 and LaGuardia zone 138 pickup and drop-off trip counts, and [MTA Subway Hourly Ridership 2020–2024](https://data.ny.gov/d/wujg-7c2s) plus [Beginning 2025](https://data.ny.gov/d/5wq4-mkjj) for daily estimated entries at station complexes 225, 607, 610 and 611. All eight series have date keys from **2022-01-01 through 2025-12-31**; two early TLC drop-off keys are partial. TLC counts are recorded yellow-taxi trips, not passengers. MTA ridership is an entry estimate, not tourist or crowding measurement. BTS flights, NOAA weather and Port Authority monthly statistics were probed but are **not final predictors**. [Source audit](../docs/DATA_SOURCE_AUDIT.md) · [coverage](../docs/HOLIDAY_COVERAGE.md)

## E. Data engineering

The pipeline checksums 48 TLC monthly partitions, projects needed columns with DuckDB, and constructs directional zone/date counts. Paginated station-level MTA SoQL queries are retained with parameters and responses before daily aggregation. Validation checks keys, schema drift, timestamps, coverage, nulls and source lineage. Generated Parquet is rebuilt locally and excluded from Git. [Architecture](../docs/PROJECT_ARCHITECTURE.md) · [source validation](../data/validation/PHASE2_VALIDATION_SUMMARY.md)

## F. Exploratory findings

Across Thanksgiving 2022–2025, mean Thanksgiving Day demand indices versus nearby same-weekday non-holiday medians were **60.7** for JFK pickups and **31.4** for LGA pickups (ordinary benchmark = 100). In complete 2022–2024 Christmas windows, Rockefeller Center station entries averaged **152.6** in the seven days before Christmas. In complete New Year transitions, Times Square entries averaged **71.6** on New Year's Eve; the daily series does not support a same-day surge claim. These are associations in recorded/estimated demand, not identified holiday effects. [EDA findings](EDA_FINDINGS.md)

![Two panels show airport taxi pickups and station entries around Thanksgiving 2025, each in its own units, with a holiday marker.](portfolio_figures/thanksgiving_demand.png)

![Rockefeller Center daily estimated station entries during December 1–25, 2025, showing uneven pre-Christmas demand.](portfolio_figures/rockefeller_december.png)

## G. Forecasting methodology

Eight separate target series are issued at midnight New York time for horizons 1–7 (horizon 7 targets issue date +6). Known-ahead calendar variables and only availability-safe demand history enter the models. Protocol A assumes a hypothetical prior-day complete feed; Protocol B simulates TLC month-end +150 days and MTA +28 days. Neither recovers exact historical publication vintages. Seasonal baselines and ElasticNet, histogram gradient boosting and LightGBM candidates were selected on 2024 validation; 2025 is a retrospective, **previously inspected** holdout. The 2024-selected policy and point predictions are frozen. [Model specification](../docs/ADVANCED_MODEL_SPEC.md) · [leakage register](../docs/LEAKAGE_RISK_REGISTER.md)

## H. Model results

The validation rule retained the seasonal baseline for all eight airport/protocol choices and Protocol A Rockefeller; advanced station models were selected for seven station/protocol choices. On matched 2025 all-horizon rows, Protocol B station WAPE went from **8.40% baseline to 6.43% champion**; the airport result remained **8.64%**. Some station series regressed, including Protocol B Rockefeller (**10.09% to 10.40%**), so this is not universal ML improvement. [Advanced evaluation](ADVANCED_MODEL_EVALUATION.md)

For the one-date-per-series **horizon-7 eligible** view, Protocol B WAPE is **8.67% airport (1,460 rows)** and **6.36% station (1,436 rows)**. The Phase 8 **all-row** station figure is **6.47% (1,460 rows)** because it retains 24 point forecasts issued before their selected model existed. The difference reflects eligibility, not a changed model. WAPE pools absolute errors and actual counts within one unit family only. [Metric manifest](PORTFOLIO_METRICS.json) · [Phase 8 reporting](PHASE8_FORECAST_PLANNING.md)

![Grouped bars compare frozen baseline and selected champion WAPE on eligible 2025 horizon-7 Protocol B rows, separately for trips and entries.](portfolio_figures/baseline_champion.png)

![Bars compare Protocol A and B eligible 2025 horizon-7 WAPE by target family; differing model policies prevent a causal lag interpretation.](portfolio_figures/protocol_comparison.png)

## H.1 Frozen 2026 generalization check

The saved policy was also scored in a separate 2026 historical simulation using source files captured November 27, 2026 and assumed availability dates. At horizon 7, Protocol A WAPE was **15.25% for airport taxi trips** and **8.68% for station entries**; Protocol B was **18.82%** and **9.07%**. Complete TLC labels end September 30, while eligible MTA labels reach November 19 after quality exclusions. These populations differ from 2025 and between protocols. Several simple station benchmarks beat the frozen advanced selection on exact matched 2026 keys, so the 2025 model ranking did not generalize uniformly. The 2026 analysis is not prospective issuance, and no 2026 prediction intervals were validated. [Detailed reconciliation](2026_FORECAST_GENERALIZATION.md) · [Dashboard source](../dashboards/app/)

## I. Forecast reliability

Corrected availability_v2 residual calibration produces 80% and 90% intervals without altering point forecasts. On eligible 2025 horizon-7 rows with available 90% bounds, coverage was **1,277/1,436 = 88.93%** for Protocol B airports and **1,276/1,436 = 88.86%** for Protocol B stations. Across the entire 2025 forecast grid, **336/40,544** intervals are unavailable; **147** point forecasts are issue-infeasible. The original Phase 7 bounds were corrected after finding calibration residuals unavailable at their issue dates. Intervals are empirical and can miss seasonal peaks. [Reliability study](FORECAST_RELIABILITY.md) · [correction](PHASE8_FORECAST_PLANNING.md)

One transparent miss: the Protocol A Rockefeller forecast issued **2025-11-28** for **2025-12-04** was **24,924** entries versus **66,770** observed; its corrected 90% interval was **16,764–33,084**. The figure includes surrounding dates so the miss is visible in context.

![Rockefeller Center actual and forecast entries from November 28 to December 8, 2025, with corrected 90% bounds; December 4 actual is far above the upper bound.](portfolio_figures/rockefeller_forecast_miss.png)

## J. Business implications

Retrospectively, direction-specific airport flows and station complexes have different holiday timing; a single blended transport number would hide those differences. The dashboard can support scenario review, highlight unusual predicted demand and expose uncertainty, but operational use would require verified source vintages, current data, recalibration and a decision process. No staffing or service intervention was tested.

## K. Limitations

Taxi trips are not airport passenger counts; station entries are not tourist counts; there is no validated daily tourism-arrival target. Actual weather and flight variables did not enter final models. TLC and MTA publication dates are simulated, with no independent source-vintage reconstruction. The 2025 comparison was already inspected before final advanced-model reporting. The 2024 selection period also supplies interval residuals, and fixed calibration can under-cover shifted holiday demand. Historical high-day alert thresholds drifted, especially for stations. There is no measured staffing/capacity effect and no live forecast deployment. [Publication analysis](../docs/FORECAST_PUBLICATION_READINESS.md)

## L. Conclusion

The project demonstrates a traceable path from official records to leakage-aware historical backtests, model selection, corrected uncertainty and a decision-oriented dashboard. Its strongest defensible result is a bounded, population-specific retrospective evaluation—not an operational performance promise.
