# NYC HolidayPulse — Phase 6 advanced model evaluation

## 1. Executive summary

Three advanced families were trained on the eight daily series under both availability protocols. The validation-locked policy selected advanced models for seven station/protocol combinations and retained the Phase 5 seasonal benchmark for all eight airport combinations and one station combination. On the previously inspected 2025 holdout, matched station WAPE improved from **8.40% to 6.43%** under publication-aware Protocol B and from **6.87% to 6.71%** under recent-data Protocol A. Two A station selections regressed in 2025. The airport policy was unchanged because no candidate met the predeclared validation improvement threshold.

## 2. Forecast targets and evaluation design

Four JFK/LGA yellow-taxi pickup/drop-off count series and four MTA station-entry series are forecast at midnight New York time for seven civil-date horizons. 2022–2023 are the primary training target years, 2024 is the chronological selection period, and 2025 is the previously inspected test period. Each protocol has 20,496 validation forecasts and 20,272 test forecasts across eight series. Each target date can appear at multiple horizons; errors are not independent. Source-release eligibility is checked before fitting. No external observed weather or flight data is used.

## 3. Phase 5 frozen benchmark

The original `selected_benchmarks.json` and baseline prediction file were preserved. The baseline policy has 16 choices selected on 2024 only, with unique forecast keys and 100% coverage. Its 2025 WAPE reconciles with the published rounded results: A JFK pickup/drop-off 11.0%/9.0%, LGA pickup/drop-off 8.8%/10.0%, and Rockefeller/Herald/Grand Central/Times Square 9.1%/6.3%/8.1%/5.6%; B respectively 8.2%/9.0%, 8.8%/10.0%, and 10.1%/7.5%/10.2%/7.1%. The numbers here were recalculated from prediction rows, not inserted into model outputs.

## 4. Candidate models

M1 is ElasticNet with train-only median imputation, missing indicators, and scaling. M2 is histogram gradient boosting with native missing-value handling. M3 is deterministic single-thread LightGBM with native missing-value handling. Pooled models are trained separately for airport trips and station entries, with labels divided by each series' training-only median. M3 also has series-specific variants. The bounded search and full feature list are in [the specification](../docs/ADVANCED_MODEL_SPEC.md).

## 5. Hyperparameter search and training protocol

There were **72 validation fits**: two configurations per main pooled family/model, five M3 pooled ablations per family/protocol (A4 configuration 0 shared with the main search), and two M3 series-specific configurations per series/protocol. Model selection used only 2024 validation rows and no shuffled folds. Validation models fit once at 2024-01-01, with 40,710 eligible A rows and 35,670 B rows; final test models fit once at 2025-01-01, with 61,206 A rows and 56,166 B rows. These counts include repeated origin/horizon examples. B's fewer training rows reflect unreleased TLC/MTA labels at the fit date. The exact search configurations and measured fit times are saved in `validation_search_results.csv`.

## 6. Validation model comparison

The best pooled A4 configuration at the target-family level gave validation WAPE: A airports M1 12.73%, M2 11.12%, M3 11.72%; A stations 10.72%, 7.03%, 7.16%; B airports 17.05%, 11.34%, 11.73%; B stations 10.96%, 7.06%, 6.96%. Family scores do not replace series-level selection. Series-specific M3 helped JFK drop-off and some station series, but pooled candidates were generally preferred when performance was similar. Airport seasonal references remained hard to beat on their individual matched series.

## 7. Feature ablation results

All M3 pooled A0–A4 configuration-0 ablations use the same validation keys. WAPE by family is:

| Protocol and target | A0 calendar | A1 + holidays | A2 + history | A3 + identity/age | A4 + comparable holiday |
|---|---:|---:|---:|---:|---:|
| A airport | 14.11% | 13.93% | 12.48% | 11.90% | 11.72% |
| A station | 12.43% | 12.31% | 7.68% | 7.31% | 7.16% |
| B airport | 14.09% | 14.17% | 12.61% | 11.67% | 11.73% |
| B station | 12.57% | 12.30% | 7.62% | 7.06% | 6.96% |

Eligible history is the largest measured improvement, especially for stations. Holiday flags alone yield small and mixed changes; B airport A4 slightly worsens relative to A3. Comparable-holiday median is null on **89.9%** of 2024 validation rows and is never filled with zero. MAE, RMSE, bias, coverage, and holiday-only ablation scores are saved with the WAPE tables. These are predictive comparisons, not causal effects.

## 8. Selected champion models

The locked rule requires at least 95% coverage and a 0.5 absolute WAPE percentage-point improvement over the frozen baseline. Candidates within 0.2 point use a simpler-family/pooled preference. The machine-readable champion policy was saved before the 2025 fit.

| Protocol | Advanced selections | Baseline retained |
|---|---|---|
| A | Herald M2 pooled c0; Grand Central M2 pooled c0; Times Square M2 pooled c1 | All four airports; Rockefeller |
| B | Rockefeller M3 pooled c0; Herald M3 pooled c1; Grand Central M2 pooled c0; Times Square M3 pooled c0 | All four airports |

All selected advanced models use A4. No ElasticNet model cleared the per-series threshold. The exact validation WAPE, baseline WAPE, selected configuration, and decision reason for each series are in `champion_model_policy.json`.

## 9. Locked 2025 comparison

Every selected champion and baseline comparison has 100% coverage on identical forecast keys. WAPE is computed within one target family, never across taxi trips and station entries.

| Target family | Protocol | Frozen baseline | Selected champion | Absolute change | Relative change |
|---|---|---:|---:|---:|---:|
| Airport | A | 10.01% | 10.01% | 0.00 pp | 0.0% |
| Airport | B | 8.64% | 8.64% | 0.00 pp | 0.0% |
| Station | A | 6.87% | 6.71% | −0.15 pp | −2.2% |
| Station | B | 8.40% | 6.43% | −1.97 pp | −23.5% |

At series level, A Herald improves 6.35%→4.71%, while A Grand Central regresses 8.06%→8.57% and A Times Square regresses 5.64%→5.75%. B Herald improves 7.47%→5.11%, Grand Central 10.23%→7.76%, and Times Square 7.07%→5.04%; B Rockefeller regresses 10.09%→10.40%. These regressions are retained because the 2024 policy was frozen. Detailed MAE, RMSE, bias, and horizon scores are in the saved CSV outputs.

## 10. Holiday forecasting performance

On 2025 station forecasts, A selected champion WAPE versus baseline was 8.29% versus 17.25% around Thanksgiving, 11.53% versus 21.77% around Christmas, and 15.34% versus 28.35% around New Year. B station figures were 7.31% versus 8.13%, 17.58% versus 20.89%, and 15.18% versus 25.86%. Airport rows are unchanged by policy. These ±7-day windows can overlap, cross a year boundary, and include incomplete late-2025 coverage; they were not separately optimized on 2025.

## 11. Protocol A/B comparison

The protocols use matched forecast keys and actual labels. A assumes a hypothetical D+1 complete feed; B simulates TLC month-end +150 days and MTA D+28 days. B's selected station WAPE is lower than A's in 2025, but its selected model mix differs; this does **not** imply delayed publication improves forecasts. The baseline airport difference also reflects different validation-selected models. A versus B is a scenario comparison, not an isolated causal effect of lag.

## 12. Interpretability findings

Seeded 2024 validation permutation tests on pooled M3 A4 models rank day of week first for B airports and both station protocols. Historical same-weekday median is a leading feature in every family/protocol; it is the top A-airport feature. Day of year and series identity are also important. The comparable-holiday median has a smaller positive signal in A and B stations, while direct holiday-window flags often have near-zero marginal permutation effect when related calendar variables are present. `history_age_days` has zero or slightly negative marginal importance in the sampled B fits. Permutation under correlated features can understate a feature's joint value; importance is predictive association, not a causal attribution.

## 13. Prediction coverage

All validation candidates and locked 2025 selected champions produced finite nonnegative predictions for every eligible forecast: **100%** coverage. No missing history was converted to zero. ElasticNet imputation and scaling were fitted only on eligible training rows. M2/M3 retained native missing history. Validation's comparable-holiday median is absent on 89.9% of rows. Partial TLC labels were excluded. The validator reconciles saved metrics to prediction rows and checks matched protocol and baseline grids.

## 14. Limitations

The 2025 baseline outcomes were already inspected in Phase 5, so this is a disciplined frozen-policy comparison on a previously observed holdout. Source publication dates are assumptions and downloaded label vintages may differ from what was historically available. The advanced fixed-fit schedule differs from B4's monthly baseline refits, limiting a strict like-for-like training recency claim for Rockefeller B. Hyperparameters use one chronological 2024 validation block, not multiple independent years; a 0.5-point threshold does not guarantee out-of-year improvement. Repeated forecasts per target date are correlated. No predictive intervals or causal effects were estimated. Pooled series medians are train-only but fixed for the scored year; structural changes in scale can hurt. Only selected advanced candidates received a 2025 prediction, preserving the one-policy evaluation.

## 15. Recommendations for Phase 7

Carry the frozen policy and the baseline fallback into any dashboard as separate, clearly labeled backtest series. Show protocol and label-vintage assumptions beside accuracy. Surface the observed 2025 regressions and holiday error slices; do not retune the 2025 policy. Before operational forecasts or stronger publication-aware claims, collect actual first-seen TLC/MTA vintages and a new prospective evaluation period. Phase 7 has not been started.
