# NYC HolidayPulse — Phase 5 baseline forecast evaluation

## 1. Executive summary

Five simple baselines were run for eight daily target series under both Phase 4 availability protocols. The benchmark was selected separately for each protocol and series on **2024 validation only**, using common-sample WAPE and at least 95% prediction coverage, then evaluated on the **2025 holdout once**. All five models produced every eligible validation/test forecast. Prior-year B3 is particularly useful around Thanksgiving and Christmas. Recent-data B1 is competitive for several stations on ordinary days. Publication-aware B1 becomes stale, especially for TLC. These are retrospective results on the currently downloaded source revisions, not a live forecast.

## 2. Forecasting target and scope

Each issue at midnight New York time predicts the current civil date through six dates ahead. Four TLC airport/direction series measure recorded yellow-taxi trips; four MTA series measure estimated station entries. Validation target dates are in 2024 and test dates in 2025. There are **20,496 eligible candidate rows per model/protocol in validation** and **20,272 in test**. A target date can appear at several horizons, so counts are of forecasts, not independent days or travelers. The two partial 2022-01-01 TLC drop-off labels are outside the scored periods and excluded from fitting. [Source: `data/forecasts/baselines/baseline_run_metadata.json`, `baseline_coverage.csv`.]

## 3. Models compared

B0 repeats the last eligible observation; B1 uses the latest eligible same-weekday observation; B2 uses an expanding same-weekday median with four-observation minimum; B3 uses the same relative day at the previous year's nearest major holiday, or 52-week prior same weekday outside ±7 holiday windows; B4 is a per-series calendar Ridge on log demand, fitted monthly with Ridge alpha 10 and a minimum of 90 available training days. All dates, release checks, fallbacks, and clipping are specified in [the model specification](../docs/BASELINE_MODEL_SPEC.md). No advanced nonlinear model, external observed variable, or contemporaneous target from another series was used.

## 4. Training and fitting protocol

Protocol A assumes a hypothetical complete prior-day demand feed. Protocol B simulates TLC month-end +150 days and a **separate, unverified** MTA D+28 policy. B0–B3 use only eligible history at each origin. B4 fits on the first day of the origin month. Validation fits use only available labels through 2023-12-31; test fits may use available labels through 2024-12-31 after model-type selection was locked. Scaler and Ridge fits are internal to each available training slice. B4 produced no negative inverse-log predictions requiring clipping in validation or test. The original sklearn 1.2.1 binary was incompatible with installed NumPy; the environment was updated to a compatible sklearn installation and `requirements.txt` now requires `scikit-learn>=1.6,<2`. [Source: prediction lineage, validation summary.]

## 5. Validation results and locked benchmark selection

The table gives **selected** 2024 validation WAPE for all seven horizons on each series; each choice was made using all 2,562 matched eligible origin/horizon forecasts for that protocol/series. WAPE is sum of absolute error divided by sum of absolute actual demand within that series.

| Series | Protocol A selected | A WAPE | Protocol B selected | B WAPE |
|---|---|---:|---|---:|
| JFK drop-off | B3 | 9.2% | B3 | 9.2% |
| JFK pickup | B1 | 10.3% | B3 | 10.5% |
| LGA drop-off | B3 | 10.9% | B3 | 10.9% |
| LGA pickup | B3 | 10.6% | B3 | 10.6% |
| Rockefeller Center (225) | B1 | 10.3% | B4 | 11.6% |
| Herald Square (607) | B1 | 6.8% | B3 | 7.7% |
| Grand Central (610) | B1 | 9.4% | B1 | 11.0% |
| Times Square (611) | B1 | 6.4% | B3 | 7.8% |

All selected models achieved 100% coverage. The selection rule, candidates, validation WAPE, tie-break, and common-sample counts are frozen in `selected_benchmarks.json`. Test outcomes were not inputs to that file. [Source: `selected_benchmarks.json`, `matched_model_metrics.csv`.]

## 6. Held-out 2025 performance

The **same selected model types** yield the following 2025 WAPE (all horizons, 2,534 eligible forecasts per protocol/series, 100% coverage):

| Series | A WAPE | B WAPE | B−A percentage points |
|---|---:|---:|---:|
| JFK drop-off | 9.0% | 9.0% | 0.0 |
| JFK pickup | 11.0% | 8.2% | −2.8 |
| LGA drop-off | 10.0% | 10.0% | 0.0 |
| LGA pickup | 8.8% | 8.8% | 0.0 |
| Rockefeller Center | 9.1% | 10.1% | +1.0 |
| Herald Square | 6.3% | 7.5% | +1.1 |
| Grand Central | 8.1% | 10.2% | +2.2 |
| Times Square | 5.6% | 7.1% | +1.4 |

The JFK-pickup Protocol B improvement reflects **different validation-selected model types** (B3 versus A's B1), not evidence that stale data improves accuracy. Within the airport category, pooled WAPE is 10.0% for A and 8.6% for B; within station entries, 6.9% for A and 8.4% for B. These category ratios sum errors and actuals within a common unit; taxi trips and station entries are never pooled together. [Source: `selected_benchmark_metrics.csv`, `matched_selected_protocols.csv`, `baseline_category_metrics.csv`.]

## 7. Holiday-period error analysis

On **matched** validation forecasts, B3 has the lowest pooled airport WAPE in the Thanksgiving, Christmas, and New Year's ±7 target-date slices: 8.7%, 9.9%, and 11.3% under either protocol. In the station category, B3 is lowest for Thanksgiving (9.3%); for Christmas, B1 under Protocol A is 18.8% versus B3 20.3%; for New Year, B2 is 18.7% under Protocol A. These event-slice rankings are retrospective diagnostics; the benchmark policy was selected on all 2024 dates, not optimized separately by holiday.

On 2025 target-date slices, B3 remains the lowest airport WAPE for Thanksgiving (5.7%) and Christmas (11.9%) and the lowest station WAPE for Thanksgiving (5.1%) and Christmas (14.4%) in Protocol A. New Year's slices are harder and differ: B3 airport WAPE is 14.6%, while B4 station WAPE is 14.3%. The locked A station benchmark instead has 28.4% WAPE on the New Year's slice, showing a possible holiday-specific improvement to test prospectively in Phase 6. Event windows overlap at Christmas/New Year and are clipped by target-year splits; 2025 Christmas does not include January 2026. Do not interpret these slices as complete independent 15-day events. [Source: `matched_holiday_metrics.csv`, `baseline_holiday_category_metrics.csv`, prediction-level pooled calculations.]

## 8. Protocol A versus Protocol B

The comparison uses identical series/origin/horizon/target keys and actual labels. For 2025 airport B1, Protocol A's reference averages **4.0 days old** at issue and has 13.1% category WAPE; B's averages **167.7 days old** and has 20.6% WAPE. For station B1, the analogous values are 4.0 days/6.9% versus 31.0 days/9.4%. B3's prior-year reference averages about 361 days old and yields identical predictions under A and B when the same reference was already released. The selected-model comparison mixes model types for some series, so it cannot isolate publication lag. Both B release rules are simulations, and current revised source labels cannot reconstruct exact historical file vintages. [Source: `matched_protocol_by_model.csv`, `matched_selected_protocols.csv`, prediction-level age/ratio calculations.]

## 9. Horizon behavior and coverage

For the locked A airport benchmark on 2025 targets, horizon-1 WAPE is 9.9% and horizon-7 is 10.1%; for A stations it is 6.8% and 6.9%. For B stations, horizon 1 is 8.1% and horizon 7 is 8.5%. B airports range narrowly from 8.6% at horizon 1 to 8.7% at horizons 4–7. These differences are small because B1/B3 often give the same forecast for a target date regardless of which of its seven origins issued it; repeated horizons are correlated. Every model produced **all 40,768 eligible validation/test forecasts per protocol**, with zero missing predictions. This coverage does not imply the early 2022 training period has complete history. [Source: `selected_benchmark_by_horizon.csv`, `baseline_coverage.csv`.]

## 10. Limitations

The 150-day TLC and 28-day MTA availability policies are assumed, not reconstructed publication records. The held-out labels are current downloaded revisions. Monthly B4 fitting can leave recently released data unused until the next first-of-month fit, by design. The validation/test periods have enough history for all five models; this finding does not generalize to a system starting without history. Same-target forecasts at seven horizons are not statistically independent. Holiday windows can cross split boundaries, and the 2025–26 New Year's window is incomplete. No confidence intervals or causal explanation are claimed.

## 11. Conclusions for Phase 6

Use the frozen per-protocol, per-series benchmark policy as the reference. Test interpretable holiday-relative adjustments and station/airport-specific interactions against it, with chronological fitting and matched forecast keys. Compare advanced candidates separately under A and B, preserving B's stale-source policies. A holiday-specific switch might help, but any rule must be chosen on validation or a new internal fold before evaluating a future holdout; the 2025 exploratory holiday comparisons above cannot be used to retune this locked test benchmark.
