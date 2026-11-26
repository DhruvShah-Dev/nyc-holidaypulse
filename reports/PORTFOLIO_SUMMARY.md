# Portfolio description drafts

**One sentence:** NYC HolidayPulse turns official TLC and MTA records into leakage-aware historical holiday demand forecasts, corrected uncertainty estimates and an interactive planning dashboard.

**50 words:** NYC HolidayPulse analyzes 2022–2025 NYC yellow-taxi airport trips and subway station entries across eight daily series. It compares seasonal baselines with advanced models under two simulated public-data availability protocols, evaluates seven-day historical forecasts and corrected prediction intervals, and presents verified holiday patterns and model limitations in a static dashboard.

**100 words:** NYC HolidayPulse is an independent forecasting portfolio project built from official NYC TLC yellow-taxi trip records and MTA station ridership estimates. Four JFK/LaGuardia pickup and drop-off flows and four subway station complexes are modeled separately. The pipeline validates source coverage, builds issue-time-safe features, selects seasonal benchmarks and advanced models on 2024 validation, and evaluates previously inspected 2025 historical forecasts. A corrected residual policy provides 80% and 90% intervals. A static React dashboard makes protocol assumptions, eligibility exclusions, holiday windows and major misses visible. The work supports analytical scenario review; simulated source publication delays and absent live data prevent operational forecast claims.

## Technical highlights

1. DuckDB processes 48 monthly TLC Parquet partitions, while paginated MTA SoQL queries preserve parameters and source lineage.
2. Seven-horizon backtests enforce issue-time availability; 2024 policy selection is frozen before 2025 scoring.
3. A Phase 8 audit corrected interval calibration availability without changing point predictions; 147 2025 issue-infeasible forecasts remain explicit.

## Business insights

1. Thanksgiving Day airport pickup indices were 60.7 at JFK and 31.4 at LaGuardia against nearby same-weekday benchmarks of 100.
2. Protocol B eligible 2025 horizon-7 WAPE was 8.67% for airport trips and 6.36% for station entries; the families have different units.
3. Rockefeller Center's 2025-12-04 observed 66,770 entries exceeded both the 24,924 point forecast and its 33,084 upper 90% bound, illustrating peak risk.

**Implemented technologies:** Python, pandas, DuckDB, scikit-learn, LightGBM, Parquet, pytest, React, TypeScript, Vite, Recharts, Vitest and Playwright.

**Limitations:** Taxi trips and station entries are proxies, not passengers or tourists; source release dates are simulated; 2025 was previously inspected; intervals can under-cover; no live forecast or measured operational outcome exists.

**Suggested GitHub description:** Historical NYC holiday transportation forecasts with availability-safe backtests, uncertainty analysis and a static dashboard.

These descriptions are unpublished drafts. [Evidence manifest](PORTFOLIO_METRICS.json) · [case study](NYC_HOLIDAYPULSE_CASE_STUDY.md)
