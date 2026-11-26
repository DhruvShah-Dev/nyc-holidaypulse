# Phase 7 prediction interval and alert method

> Phase 8 correction (2026-11-25): Phase 7 checked observed-label release by calibration freeze but did not exclude 147 2024 selected station residual forecasts per calibration phase whose model fit date followed their forecast issue. The original policy and outputs remain historical audit artifacts. Use `data/forecasts/reliability_availability_v2/calibration_policy_v2.json` and its v2 intervals/alerts for reporting. The same U1 primary method, fallback, quantile formula and label-release rules apply. See [Phase 8 report](../reports/PHASE8_FORECAST_PLANNING.md) and [observation audit](../data/validation/PHASE8_VALIDATION_SUMMARY.md).

## Frozen inputs and roles

The point forecast is the untouched Phase 6 `selected_champion` prediction, including Phase 5 baseline fallbacks. The champion policy was chosen on 2024 validation and refitted for 2025 as documented in `ADVANCED_MODEL_SPEC.md`. Calibration uses 2024 validation residuals from the **same selected model type and configuration** as the 2025 champion, but the fitted parameter values differ across years. The 2024 residuals were also in the model-selection year, so calibration is not independent of model selection. The 2025 outcomes are used only for retrospective evaluation after this policy is frozen. Source labels are current downloaded vintages, not reconstructed historical first-publication versions.

## Calibration chronology and source availability

The descriptive 2024 diagnostic uses 2024-01-01 through 2024-04-30 residuals whose labels are available by **2024-10-01** under the applicable scenario, and assesses 2024-10-01 through 2024-12-31. The locked 2025 policy uses 2024 validation residuals whose labels are available by **2025-01-01**. A/B source-release rules are unchanged: Protocol A complete D+1; Protocol B TLC latest required source-month end +150 days and MTA D+28. In B, late-2024 TLC residuals are excluded at the January 2025 cutoff. No source-partial label enters calibration. The final intervals are fixed for the whole 2025 evaluation, with no 2025 residual update. Forecasts issued before a calibration cutoff, including late-December origins for early-January targets, receive **missing intervals**. Missing is not a zero-width interval.

Calibration quantiles and the fallback order are saved in `data/forecasts/reliability/calibration_policy.json` **before** 2025 point/outcome rows are read by `calibrate_intervals.py`. The policy records the frozen Phase 6 champion and Phase 5 benchmark SHA-256 hashes, source rules, dates, group sample sizes, and quantiles.

## Interval candidates and formula

For each target nominal coverage `c` in `{0.8, 0.9}`, let `r=|actual−point|` from source-available calibration rows. Sort `n` residuals and use position `min(n−1, ceil((n+1)c)−1)` in zero-based indexing. This finite-sample style quantile is a deterministic convention, **not** a claim of distribution-free coverage under temporal dependence or model selection. Each forecast interval is `[max(0, point−q), point+q]`. The nonnegative lower bound respects count targets; clipping is recorded. For the 2025 evaluated rows, no lower bound required clipping, so clipping did not change empirical coverage. An interval needs at least 100 residual forecast rows and 20 distinct target dates; otherwise fallback proceeds. Its sample size records both counts.

- **U0:** one absolute residual quantile per protocol and series, pooling horizons.
- **U1 (primary):** absolute residual quantiles per protocol, series, and horizon.
- **U2:** protocol, target-family, and horizon quantiles of residual divided by a series' 2022–2023 source-available median. The quantile is multiplied by that same frozen series scale for bounds. Airports and stations are never pooled together.

The predeclared fallback is U1 → U0 → U2; if all groups are insufficient, bounds stay null. U0/U1/U2 were compared descriptively on 2024 October–December without using 2025 outcomes to choose the primary method. The same methods and a shorter January–April calibration window appear as **retrospective** 2025 sensitivity checks; they do not alter the primary policy. The 2024 diagnostic is not independent model-selection validation and may not generalize to 2025.

## Evaluation definitions

Coverage is `mean(lower ≤ actual ≤ upper)` over available intervals. Availability is available intervals divided by eligible forecast rows. Mean/median width and width divided by median actual demand are reported within a target family or series. Lower and upper miss rates count `actual < lower` and `actual > upper`. Undercoverage and overcoverage gaps are respectively `max(nominal−empirical,0)` and `max(empirical−nominal,0)`. Winkler score is `width + 2/α·(lower−actual)` for a lower miss or `width + 2/α·(actual−upper)` for an upper miss, with `α=1−c`. Same target dates occur at several horizons; 400 seeded calendar-week block bootstrap replicates give descriptive family coverage intervals while keeping repeated origin forecasts in their target-date week. They do not remove model-selection or source-vintage limitations.

Holiday ±7 indicators come from Phase 3/4. The 2025 Thanksgiving ±7 period is complete. Christmas and New Year's ±7 windows cross outside the saved 2025 evaluation period; their anchor days are shown as small-sample case studies, not complete-window estimates. Horizon-specific outputs retain all issue forecasts; the alert summary uses one shortest-horizon saved forecast per target date to avoid counting the same event multiple times.

## High-demand thresholds and alerts

For the locked 2025 assessment, each series' high-demand threshold is the empirical 90th percentile of **2022–2024 complete labels available by 2025-01-01** in the target weekday × November-15–January-7 season context. Contexts with fewer than 12 dates fall back to weekday (at least 50), then all available series days. A separate 2024 diagnostic threshold uses 2022–2023 source-available labels by 2024-10-01. Threshold rows record context, count, maximum target date, latest assumed release date, and fit cutoff. Forecast origins before a threshold cutoff are ineligible for alerts.

Three distinct alert rules are scored: point forecast above threshold, upper 90% bound above threshold (risk-sensitive **potential-demand** alert), and lower 90% bound above threshold (high-confidence category). The upper-bound rule does not imply the high-demand event is more likely than not. Precision, recall, F1, false-positive/negative rates, and alert frequency are computed from aligned target-date outcomes; a no-alert precision is undefined rather than zero. Historical thresholds are fixed before 2025 outcomes and can drift relative to later demand levels.

## Reproduce

From the project root, with Phase 6 outputs present:

```powershell
python src/calibrate_intervals.py
python src/evaluate_demand_alerts.py
python src/evaluate_intervals.py
python src/validate_forecast_reliability.py
python src/build_reliability_notebook.py
python -m pytest -q
```

Only small policy/metadata files are retained in Git; generated historical Parquet/CSV output is rebuilt locally. The code does not retrain any point model, change the champion policy, produce future forecasts, or build a dashboard.
