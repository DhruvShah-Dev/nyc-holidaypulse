# NYC HolidayPulse — Phase 7 forecast reliability

> Phase 8 availability correction: The Phase 7 source-label cutoff was valid under the stated assumptions, but 147 selected 2024 station residual predictions per calibration phase had model fit dates after their forecast issues. Use the corrected v2 policy and metrics described in [Phase 8](PHASE8_FORECAST_PLANNING.md) for reporting. The original values below are retained as the Phase 7 historical result.

## 1. Executive summary

The frozen Phase 6 champion point forecasts were wrapped in source-aware historical residual intervals. On the 2025 comparison, the primary 90% intervals achieved **88.8%–91.8%** empirical coverage across the four protocol/target-family groups; 80% intervals achieved **74.0%–80.1%**. This pooled closeness to nominal hides substantial station and holiday variation. The 2024 chronological diagnostic quarter undercovered severely, especially for stations, showing that residual widths can fail under seasonal shifts. Upper-bound high-demand alerts recovered most true high days but fired on 43%–94% of evaluated targets, limiting usefulness for triage. No champion was retrained or reselected.

## 2. Frozen champion policy

The input is the original Phase 6 `selected_champion` row on each protocol/series/origin/horizon key. It preserves the Phase 5 seasonal baseline for every airport series and one Protocol A station; seven station/protocol choices use Phase 6 advanced models. Recomputed point forecasts and actuals exactly match the saved Phase 6 comparison. The original 2025 family WAPE remains A airports 10.01%, A stations 6.71%, B airports 8.64%, and B stations 6.43%. The Phase 6 model-selection policy and model artifacts were untouched. The reliability policy stores SHA-256 references to the frozen champion and baseline JSON files.

## 3. Uncertainty methodology

Three absolute-residual quantile candidates were implemented: U0 per series pooling horizons, U1 per series and horizon, and U2 per target family and horizon after scaling residuals by a 2022–2023 training-only series median. Airports and stations are never scaled or pooled together. The predeclared primary method is **U1**, with U0 then U2 as minimum-sample fallbacks. Bounds are `max(0, point−q)` and `point+q` at 80% and 90%. The 90% interval contains the 80% interval. Minimum calibration is 100 forecast residuals and 20 distinct target dates. No 2025 bound needed lower clipping, so clipping did not affect measured coverage. The exact quantile formula, fallback, width and Winkler definitions are in [the method specification](../docs/PREDICTION_INTERVAL_METHOD.md).

## 4. Calibration data availability

For the 2025 policy, 2024 champion residuals were included only when their target label was complete and source-available by **2025-01-01**. Protocol B excludes late-2024 TLC labels under month-end +150 days and recent MTA labels under D+28. A separate descriptive diagnostic calibrated on eligible January–April 2024 residuals by 2024-10-01 and assessed October–December 2024. Forecasts issued before either calibration cutoff have missing intervals; **336 of 40,544** locked 2025 issue forecasts are missing for this reason, leaving **40,208** available (99.17%). The missing rows are early-January targets forecast from late-December 2024 origins. The 2024 policy was selected on 2024 outcomes, so even source-correct calibration is not independently selected-model calibration.

## 5. 80% and 90% interval results

Empirical coverage is explicitly compared with nominal coverage. Width units are recorded yellow taxi trips for airports and estimated station entries for stations; they are not combined.

| Protocol, target | Empirical 80% | Mean 80% width | Empirical 90% | Mean 90% width |
|---|---:|---:|---:|---:|
| A airport | 80.1% | 946 | 91.5% | 1,386 |
| A station | 78.1% | 15,896 | 91.8% | 23,961 |
| B airport | 79.5% | 850 | 88.8% | 1,141 |
| B station | 74.0% | 14,228 | 88.9% | 20,181 |

Mean 90% width is 73% of typical A airport demand, 30% of typical A station demand, 60% of typical B airport demand, and 25% of typical B station demand, where typical is the family median actual demand. Station B's 80% undercoverage is materially larger than its 90% gap. Lower/upper miss rates, median widths, interval availability, and Winkler scores are saved in `interval_metrics.csv`. A 400-replicate calendar-week block bootstrap gives descriptive 95% ranges for 90% coverage: A airport 89.3%–93.7%, A station 89.5%–93.9%, B airport 86.7%–91.2%, and B station 84.7%–92.8%. These intervals account for repeated target dates within a calendar-week block, but not calibration/model-selection uncertainty.

## 6. Airport and station differences

At series level, B 90% coverage ranges from 85.6% for JFK drop-offs to 90.2% for LGA pickups, and from 87.5% for Rockefeller to 90.2% for Times Square. A ranges from 88.1% JFK drop-offs to 93.8% LGA pickups, and from 88.4% Grand Central to 97.1% Herald Square. Station intervals are narrower under B than A in both absolute and typical-demand-relative terms, but their 80% coverage is worse. Thus pooled 90% coverage alone would overstate reliability.

## 7. Horizon reliability

From horizon 1 to 7, point WAPE changes only modestly: A airport 9.90%→10.10%, A station 6.69%→6.74%, B airport 8.58%→8.67%, and B station 6.41%→6.47%. Empirical 90% coverage by horizon spans 91.36%–91.71% for A airports, 91.30%–92.13% for A stations, 88.65%–88.93% for B airports, and 88.58%–89.21% for B stations. There is no practically large monotonic deterioration over seven days. Widths are horizon-specific under U1; B airport widths happen to be equal across horizons. Matched A/B target/origin/horizon records carry identical actuals, but the point-model mix and source availability differ.

## 8. Holiday-specific uncertainty

Only the 2025 Thanksgiving ±7 window is complete in the saved test year. Its 90% coverage is A airport **85.0%**, A station **84.3%**, B airport **90.0%**, and B station **82.9%** across four series and 15 target dates per family. A station forecasts underpredict on average by about 3,426 entries in this window, and B by about 4,078. Airport pickup/drop-off behavior is mixed: A JFK pickup covers only 60% of Thanksgiving-window forecasts, while A LGA pickup covers 100%; the latter is still one event.

Christmas and New Year's ±7 windows cross the test boundary and are **not reported as complete windows**. Anchor-day case studies show B station 90% coverage of 0% on Christmas Eve and 25% on Christmas Day, driven mainly by overforecasting at Herald, Grand Central, and Times Square; B's four New Year's Day station forecasts all miss, but that date has only one eligible issue per series after the cutoff. Rockefeller's 2025-12-19 actual was 50,300 entries versus a B point forecast of 42,272; its 90% upper bound of 48,571 missed the pre-Christmas demand. Times Square's 2025-12-31 actual was 92,691 versus a B forecast of 136,655, below its 90% lower bound. These are case studies, not estimates of future holiday frequency. The wider November-15–January-7 season also undercovers for several series, especially B Rockefeller (40.8% 90% coverage) and B Grand Central (56.3%).

## 9. High-demand detection

The fixed high-day definition is observed demand above the **training-only 90th percentile** for a series' weekday × holiday-season context, with minimum-count fallbacks. For 2025 thresholds, only 2022–2024 complete labels available by 2025-01-01 are eligible. One shortest-horizon forecast per target date is scored, giving 1,460 series-date observations per protocol/family. Upper-bound alerts mean potential high demand, not probability above 50%; lower-bound alerts are a separate high-confidence category.

| Protocol, target | Point precision / recall | Upper-90 precision / recall | Upper alert frequency |
|---|---:|---:|---:|
| A airport | 45.5% / 43.9% | 19.6% / 95.3% | 49.2% |
| A station | 79.2% / 64.8% | 68.0% / 98.5% | 93.9% |
| B airport | 64.7% / 49.4% | 26.9% / 96.6% | 42.7% |
| B station | 85.5% / 53.2% | 70.0% / 98.4% | 93.7% |

The station threshold labels 65%–67% of 2025 station observations as high, despite being the 90th percentile of the older eligible reference. This is a threshold-drift finding, not evidence that two-thirds of days are intrinsically unusual. Upper-bound station alerts fire on nearly every date and offer little filtering value. Full confusion counts, F1, false-positive/negative rates, holiday misses, and the sparse high-confidence category are saved in the alert tables. The high-confidence rule has near-zero recall and is not a useful primary alert.

## 10. Protocol A/B comparison

A/B coverage and alerts are compared on identical series, target dates, horizons, and actual observations. B's mean 90% widths are narrower for both families, while B's coverage is lower: airport 88.8% versus A 91.5%, station 88.9% versus A 91.8%. On 10,052 matched available forecasts per family, the B−A 90% coverage differences are −2.71 and −2.85 percentage points. Paired calendar-week block bootstrap 95% ranges are −4.36 to −1.03 points for airports and −6.48 to −0.37 points for stations. This cannot isolate publication lag because the Phase 6 champion model mix differs by protocol and the fixed calibration samples differ. Both B release rules are assumed simulations.

## 11. Robustness and sensitivity

In the chronological 2024 October–December descriptive check, U1 90% coverage was only 85.2% for B airports, 60.9% for B stations, 81.5% for A airports, and 80.3% for A stations. U0 and U2 were similar; U2 was slightly better for stations but still substantially undercovered. These are not independent model-selection results. Retrospective 2025 U0/U2 coverage stays near U1 at family level, while a shorter January–April U1 calibration window reduces 2025 90% coverage to 87.5% B airports, 81.9% B stations, 86.1% A airports, and 89.6% A stations. The shorter-window result shows sensitivity to calibration period. No sensitivity outcome changed the frozen U1 policy or Phase 6 champion.

## 12. Known methodological limitations

2024 residuals were used in the Phase 6 model-selection year; their reuse for calibration can be optimistic. The 2025 baseline and point-model comparison were already inspected in Phase 5/6. Seven issue forecasts for one target date are correlated, and holiday event counts are tiny. Residual quantiles are not guaranteed distribution-free coverage under dependence, model refitting, drift, or source revisions. TLC +150 days and MTA +28 days are simulated publication policies, not verified first-seen vintages. Fixed January calibration leaves late-December origins without intervals for early-January targets and does not adapt to drift. Historical threshold drift makes the station high-day label operationally weak. Ordinary/holiday pooled metrics should not be read as event-independent probabilities.

## 13. Recommendations for Phase 8

Carry point forecasts, intervals, availability status, calibration cutoff, and source-policy caveats together in any presentation. Keep upper-bound alerts labeled as risk-sensitive and show their alert frequency; do not use them as a sparse station alert. Study a prospectively collected publication log, an independent post-selection calibration year, and drift-aware thresholds before operational claims. Preserve the frozen Phase 6/7 policies for comparison. No Phase 8 dashboard or future forecast was built here.
