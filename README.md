# NYC HolidayPulse

[![MIT License](https://img.shields.io/badge/code%20license-MIT-blue.svg)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](requirements.txt) [![React](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)](dashboards/app/package.json) [![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)](dashboards/app/package.json)

**Historical holiday transportation demand forecasts for four NYC airport yellow-taxi trip flows and four subway station-entry series.** The project tests seven-day forecasts against a previously inspected 2025 holdout and shows where public-data timing and uncertainty matter for planning. This is an independent portfolio analysis, not a live service.

**Explore:** [Executive case study](reports/NYC_HOLIDAYPULSE_CASE_STUDY.md) · [Dashboard source](dashboards/app/) · [Verified metrics](reports/PORTFOLIO_METRICS.json) · [Architecture](docs/PROJECT_ARCHITECTURE.md)

**Tags:** `transportation-analytics` · `time-series-forecasting` · `holiday-demand` · `nyc-open-data` · `forecast-reliability` · `data-visualization`

![NYC HolidayPulse dashboard executive overview, showing historical forecast accuracy, protocol controls and separate airport and station results.](dashboards/screenshots/executive-overview-desktop.png)

<p align="center"><em>Executive dashboard: historical 2025 evaluation, with distinct airport and station measures.</em></p>

## At a glance

| Scope | Design | Release |
|---|---|---|
| 8 daily series: 4 airport taxi flows and 4 subway station complexes | 7 civil-date horizons; midnight New York issue | Static, historical dashboard and reproducible Python pipeline |
| 2022–2023 training, 2024 validation, 2025 test | Protocol A timely-feed scenario; Protocol B simulated source delays | 90% residual intervals and issue-feasibility audit |

## What the evidence says

- On issue-feasible 2025 **horizon-7 Protocol B** forecasts, WAPE was **8.67%** for airport taxi trips (1,460 rows) and **6.36%** for station entries (1,436 rows). The earlier **6.47%** station figure includes 24 issue-infeasible rows. [Verified metric manifest](reports/PORTFOLIO_METRICS.json)
- Corrected 90% intervals contained 1,277/1,436 airport and 1,276/1,436 station outcomes in that view: **88.93%** and **88.86%** empirical coverage. Nominal coverage is not a guarantee.
- 2024 validation retained seasonal baselines for all airport series under both protocols; advanced models were chosen for seven station/protocol combinations. The 2025 holdout had been inspected before final model reporting. [Model evaluation](reports/ADVANCED_MODEL_EVALUATION.md)
- Rockefeller Center's 2025-12-04 Protocol A forecast missed sharply: **24,924 predicted** versus **66,770 observed** entries, outside the 16,764–33,084 corrected interval. [Case study](reports/NYC_HOLIDAYPULSE_CASE_STUDY.md)

## Method and data

The source period is **2022-01-01 through 2025-12-31**. [NYC TLC yellow-taxi Parquet](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) supplies JFK and LaGuardia pickup/drop-off trip counts; [MTA 2020–2024](https://data.ny.gov/d/wujg-7c2s) and [MTA beginning 2025](https://data.ny.gov/d/5wq4-mkjj) hourly ridership supply daily entries for Rockefeller Center, Herald Square, Grand Central and Times Square complexes. DuckDB aggregates monthly TLC partitions; paginated SoQL queries collect station data. BTS, NOAA and Port Authority sources were investigated but **not** final predictors.

At each midnight New York issue, seven civil-date horizons use known-ahead calendar features and availability-safe demand history. Protocol **A** assumes a hypothetical timely feed. Protocol **B** simulates TLC month-end +150 days and MTA +28 days; these are assumed delays, not recovered publication vintages. Frozen seasonal baselines are compared with ElasticNet, histogram gradient boosting and LightGBM candidates using 2024 validation. Corrected residual intervals and planning indicators are evaluated retrospectively. [Architecture](docs/PROJECT_ARCHITECTURE.md) · [leakage controls](docs/LEAKAGE_RISK_REGISTER.md)

## Dashboard

Five static React/TypeScript pages cover executive results, airport trips, subway entries, model reliability and holiday planning. Controls select protocol, horizon, period, family, location, holiday, target dates and issue-feasibility audit mode. The app reads generated JSON only; there is no backend or credential. Taxi trips and station entries are never pooled into one demand total. [Design](docs/DASHBOARD_DESIGN.md) · [metric definitions](docs/DASHBOARD_METRIC_DEFINITIONS.md)

| Model comparison | Forecast miss audit |
|---|---|
| ![2024 validation comparison of seasonal baselines and selected models](reports/portfolio_figures/baseline_champion.png) | ![Rockefeller Center December 2025 forecast miss, showing prediction interval and observed entries](reports/portfolio_figures/rockefeller_forecast_miss.png) |

These figures are generated from the project reporting facts. The [case study](reports/NYC_HOLIDAYPULSE_CASE_STUDY.md) explains their denominators and limitations.

## Reproduce locally

Python 3.11+ and Node 22 are recommended. Generated source and reporting Parquet are excluded from Git. To rebuild from official sources, allow roughly 2.77 GB for the 48 TLC monthly files. Download scripts preserve checksums and query parameters; see the [source audit](docs/DATA_SOURCE_AUDIT.md). After the frozen Phase 8 reporting facts have been reconstructed, this tested path rebuilds the static dashboard and portfolio assets:

```powershell
python -m pip install -r requirements.txt
python src/validate_forecast_reporting.py
python src/build_dashboard_data.py
python src/build_portfolio_assets.py
python -m pytest -q
cd dashboards/app
npm ci
npm test
npm run test:e2e
npm run build
npm run dev
```

Open `http://127.0.0.1:5173/nyc-holidaypulse/`. To reconstruct the prerequisite reporting facts from source, follow the acquisition, feature, baseline, advanced-model, reliability and corrected reporting sequences in [the project plan](PROJECT_PLAN.md), [source validation](data/validation/PHASE2_VALIDATION_SUMMARY.md), [feature protocol](docs/FORECAST_ORIGIN_PROTOCOL.md), [baseline evaluation](reports/BASELINE_FORECAST_EVALUATION.md), [advanced evaluation](reports/ADVANCED_MODEL_EVALUATION.md) and [Phase 8 report](reports/PHASE8_FORECAST_PLANNING.md). The frozen policy JSON files and source manifests identify the intended run. [Reporting model](docs/REPORTING_DATA_MODEL.md) · [release checks](docs/PUBLICATION_READINESS.md)

## Quality and scope

Source checks cover schemas, daily coverage, joins, partial keys and lineage. Forecast checks enforce issue-time availability, frozen 2024 selection, 2025 eligibility and corrected interval bounds. Python, frontend and browser tests plus deterministic export hashes support the release. [Phase 10 validation](data/validation/PHASE10_VALIDATION_SUMMARY.md)

The data do **not** measure airport passengers or tourists. Source publication lags are simulated; source vintages, real-time data freshness, independent calibration and operational impacts remain unverified. The 2025 holdout was previously inspected. No live future forecast is produced. The dashboard is not an official TLC or MTA product.

## Repository map

`src/` acquisition, engineering and modeling · `sql/` transformations · `tests/` checks · `docs/` contracts and audits · `reports/` findings and case study · `dashboards/app/` static browser app · `data/validation/` compact evidence. Raw records, generated Parquet, model binaries, caches and local dependencies are excluded from Git.

## License and attribution

Original project code is available under the [MIT license](LICENSE). The source datasets and third-party assets retain their publishers' terms; see [data and asset attribution](docs/DATA_AND_ASSET_ATTRIBUTION.md). No source-data license is implied by the project code license.
