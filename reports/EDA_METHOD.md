# Phase 3 analytical method

## Inputs and measures

The analysis reads the three Phase 2 Parquet tables without changing source exclusions. TLC values are recorded **yellow taxi trips** by airport zone (JFK 132, LaGuardia 138), direction, and local service date. Pickup and drop-off counts are separate measures; adding them does not yield unique travelers. The date is extracted from timezone-naive TLC timestamps interpreted as New York local wall-clock values, an unresolved source convention. MTA values are **estimated subway station entries** at complex IDs 225, 607, 610, and 611, not attraction visits. The four stable IDs span a 2024/2025 dataset boundary with documented name and coordinate changes.

The two TLC drop-off rows on 2022-01-01 have partial prior-month coverage. They remain in the source reconciliation but are excluded from analytical summaries and cross-source complete-date comparisons. No missing value is replaced with zero. The TLC validity rules exclude pickup dates outside the named source month, reversed timestamps, and trips over 24 hours, as established in Phase 2.

## Calendar and windows

Thanksgiving is the fourth Thursday in November. Christmas Eve/Day and New Year's Eve/Day use their civil dates. The calendar includes signed distance from each holiday, weekday, weekend, and the November 15–January 7 season. Only 2022–23, 2023–24, and 2024–25 are complete 54-day seasons. The primary event study uses 15 dates from day −7 through +7 around Thanksgiving, Christmas Day, or New Year's Day. Complete Christmas event studies end in 2024; the complete 2025 Christmas **core** (Dec 23–26) is reported separately. Complete New Year event studies are Jan 2023, 2024, and 2025. The 2025–26 New Year and full season are never marked complete. Christmas and New Year ±7 windows overlap, so their totals cannot be added as disjoint periods.

For each event date and series, the comparable-day baseline is the median of observations on the same weekday within ±56 calendar days. Dates within ±7 days of *any* Thanksgiving, Christmas Day, or New Year's Day are excluded from the baseline. The event date itself is excluded. At least three comparison dates and a positive median are required. This yields a local, weekday-matched descriptive benchmark, not a counterfactual holiday effect. The 56-day span gives complete late-2025 comparisons near the data boundary while remaining within nearby weeks.

`index = 100 × observed / comparable median`; `percent deviation = index − 100`. The event-day index, pre/post seven-day mean of daily indices, and complete 15-day observed and baseline totals are separate summaries. Annual totals and raw year-over-year changes use observed counts. The `holiday_anchor_yoy.csv` table includes both raw anchor-day year-over-year change and index year-over-year change; the latter adjusts for the local ordinary-day level and weekday mix. It is not a causal trend adjustment. The `standardized_indices.csv` table divides each complete-date observation by its own series' median in that year and multiplies by 100, allowing different units to be plotted together.

## Statistical diagnostics

Daily coefficient of variation is standard deviation divided by mean. Skewness uses SciPy's sample estimate. Autocorrelation is the Pearson correlation of a series with itself lagged 1, 7, 14, or 28 days. Peaks and lows remain observed values; no holiday spikes are discarded. Weekday profiles and monthly heatmaps show raw mean daily counts, and annual tables preserve totals and observed day counts.

Cross-source comparisons use the 1,460 dates with all eight complete series. Each of the four airport measures is paired with each station at lags −7, −3, −1, 0, +1, +3, +7. Positive lag means the airport series precedes the station series. Correlations are shown for raw levels, year-and-weekday-demeaned levels, and daily percentage changes. Demeaning removes average annual level and weekday pattern but does not remove holidays, weather, secular changes within a year, or source revisions. The 336 pair/lag/method values are exploratory; no lag is selected as statistically significant after multiple comparisons. No passenger flow or causal relationship can be inferred from these aggregates.

## Reproduction and interpretation

Run `python src/phase3_eda.py`, `python src/validate_eda.py`, and `python src/build_eda_notebooks.py` from the project root. Machine tables are written under `data/analysis/`, figures under `reports/figures/`, and executed notebooks under `notebooks/`. The 2025 Christmas core rows are in `holiday_2025_complete_core.csv`; all full-window comparisons are in `holiday_relative_day.csv` and `holiday_comparisons.csv`. Current-file publication dates and historical data vintages were not reconstructed. Observed MTA station entries and TLC counts cannot automatically serve as predictors at a future forecast issue date; the Phase 2 publication-aware protocol still applies.
