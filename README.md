# NYC HolidayPulse — Holiday Transportation Demand Forecasting & Intelligence

[![MIT License](https://img.shields.io/badge/code%20license-MIT-blue.svg)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](requirements.txt) [![React](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)](dashboards/app/package.json) [![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)](dashboards/app/package.json)

**How accurately can public data anticipate NYC holiday transportation demand?** NYC HolidayPulse tracks four airport yellow-taxi trip flows and four estimated subway station-entry series, then evaluates seven-day forecasts against eligible historical observations. The 2025 issue-feasible Protocol B horizon-7 WAPE was **8.67% for airport trips** and **6.36% for station entries**. The frozen 2026 historical simulation scored **18.82%** and **9.07%** under the same protocol. These are different source populations and demand units, and the 2025 test was previously inspected. This is an independent portfolio analysis, not a live service.

**Explore:** [Live dashboard](https://dhruvshah-dev.github.io/nyc-holidaypulse/) · [Dashboard source](dashboards/app/) · [2026 generalization report](reports/2026_FORECAST_GENERALIZATION.md) · [2025 verified metrics](reports/PORTFOLIO_METRICS.json) · [Visual redesign and validation](docs/PHASE15B1_VISUAL_FIRST_REDESIGN.md)

**Tags:** `transportation-analytics` · `time-series-forecasting` · `holiday-demand` · `nyc-open-data` · `forecast-reliability` · `data-visualization`

![NYC HolidayPulse 2026 historical simulation dashboard with separate airport taxi and station-entry accuracy charts, matched benchmarks, and coverage.](dashboards/screenshots/phase15b1/after/2026-simulation-desktop.png)

<p align="center"><em>Frozen 2026 historical simulation. Taxi trips and estimated station entries use separate demand units; no prospective forecasts have been issued.</em></p>

## At a glance

| Scope | Design | Release |
|---|---|---|
| 8 daily series: 4 airport taxi flows and 4 subway station complexes | 7 civil-date horizons; midnight New York issue | Static, historical dashboard and reproducible Python pipeline |
| Original: 2022–2023 training, 2024 validation, 2025 test | Protocol A timely-feed scenario; Protocol B simulated source delays | 2025 residual intervals; separate 2026 simulation and readiness audit |

## What the evidence says

- On issue-feasible 2025 **horizon-7 Protocol B** forecasts, WAPE was **8.67%** for airport taxi trips (1,460 rows) and **6.36%** for station entries (1,436 rows). The earlier **6.47%** station figure includes 24 issue-infeasible rows. [Verified metric manifest](reports/PORTFOLIO_METRICS.json)
- Corrected 90% intervals contained 1,277/1,436 airport and 1,276/1,436 station outcomes in that view: **88.93%** and **88.86%** empirical coverage. Nominal coverage is not a guarantee.
- 2024 validation retained seasonal baselines for all airport series under both protocols; advanced models were chosen for seven station/protocol combinations. The 2025 holdout had been inspected before final model reporting. [Model evaluation](reports/ADVANCED_MODEL_EVALUATION.md)
- Rockefeller Center's 2025-12-04 Protocol A forecast missed sharply: **24,924 predicted** versus **66,770 observed** entries, outside the 16,764–33,084 corrected interval. [Case study](reports/NYC_HOLIDAYPULSE_CASE_STUDY.md)

## 2026 historical simulation

The Phase 5/6 selected policy was frozen before scoring verified 2026 targets. This is an **out-of-time historical simulation using source files captured on November 27, 2026 and explicit availability assumptions**. It is not a blind or prospective test. Complete TLC airport labels end September 30; eligible MTA station labels reach November 19, with declared missing-hour and ambiguous DST days excluded. The original 2025 outputs and policy remain unchanged. [Evaluation protocol](docs/2026_FORECAST_EVALUATION_PROTOCOL.md) · [Full report](reports/2026_FORECAST_GENERALIZATION.md)

At the primary horizon 7, the saved policy's WAPE is **15.25% for airport trips and 8.68% for station entries under Protocol A**, versus **18.82% and 9.07% under Protocol B**. These are separate demand units. Several frozen simple station benchmarks outperform the saved advanced models on matched forecast keys; the 2026 results did not reselect the champion policy. A hypothetical January 2026 refit and target-date weighting sensitivity are reported separately. These historical simulations and rehearsals are not prospective evidence.

The Phase 14C prospective issuer source, policies, documentation and synthetic tests are published separately from the historical dashboard. Owner-bound authorization and the immutable registry were tested with isolated synthetic inputs; **187 repository tests passed** in that phase's local validation. A genuine forecast requires explicit owner approval and fresh, verified inputs. The local publication audit found an authorization request and rehearsals, but no issuance ledger or issued package directory. No genuine forecast was confirmed. There is no live forecasting service.

| Frozen policy by protocol | Selected station models versus frozen benchmarks |
|---|---|
| ![Horizon-7 2026 historical-simulation WAPE for airport taxi trips and station entries under Protocols A and B](reports/portfolio_figures/phase13_protocol_wape.png) | ![Matched-key 2026 station forecast WAPE for the frozen selected policy and seasonal benchmarks](reports/portfolio_figures/phase13_matched_benchmarks.png) |

The benchmark chart uses exact matched issue/target keys. Station 225's Protocol B B4 benchmark follows a later monthly fitting schedule than the saved estimator. The figures can be regenerated with `python src/build_phase13_figures.py` after rebuilding the versioned Phase 13 evaluation files.

## Method and data

The original evaluation source period is **2022-01-01 through 2025-12-31**; the separate 2026 extension uses verified targets through September for TLC and November 19 for MTA. [NYC TLC yellow-taxi Parquet](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) supplies JFK and LaGuardia pickup/drop-off trip counts; [MTA 2020–2024](https://data.ny.gov/d/wujg-7c2s) and [MTA beginning 2025](https://data.ny.gov/d/5wq4-mkjj) hourly ridership supply daily entries for Rockefeller Center, Herald Square, Grand Central and Times Square complexes. DuckDB aggregates monthly TLC partitions; paginated SoQL queries collect station data. BTS, NOAA and Port Authority sources were investigated but **not** final predictors.

At each midnight New York issue, seven civil-date horizons use known-ahead calendar features and availability-safe demand history. Protocol **A** assumes a hypothetical timely feed. Protocol **B** simulates TLC month-end +150 days and MTA +28 days; these are assumed delays, not recovered publication vintages. Frozen seasonal baselines are compared with ElasticNet, histogram gradient boosting and LightGBM candidates using 2024 validation. Corrected residual intervals and planning indicators are evaluated retrospectively. [Architecture](docs/PROJECT_ARCHITECTURE.md) · [leakage controls](docs/LEAKAGE_RISK_REGISTER.md)

## Dashboard

The Phase 15A.1 interface separates observed historical demand, 2025 forecast evaluation, the frozen 2026 historical simulation, and a reserved prospective forecast view. The initial simulation view loads a compact reporting export; 2025 row-level records load only when its evaluation is opened. [Integration](docs/PHASE15A1_DASHBOARD_INTEGRATION.md) · [metric contract](docs/2026_DASHBOARD_METRIC_CONTRACT.md) · [performance](docs/PHASE15A1_PERFORMANCE_REVIEW.md) · [design system](docs/PHASE15A_DESIGN_SYSTEM.md) · [validation](data/validation/PHASE15A1_VALIDATION_SUMMARY.md)

Phase 15B.1 reduces persistent dashboard prose, adds visual comparisons, and puts detailed definitions and limitations in an accessible Methodology drawer. The frozen evaluation and issuance data remain unchanged. [Redesign](docs/PHASE15B1_VISUAL_FIRST_REDESIGN.md) · [content hierarchy](docs/DASHBOARD_CONTENT_HIERARCHY.md) · [validation](data/validation/PHASE15B1_VALIDATION_SUMMARY.md)

The current dashboard leads with KPIs, actual-versus-forecast demand, source-level accuracy, and interval coverage. The Methodology drawer holds definitions and limitations. The [complete Phase 15B.1 screenshot set](dashboards/screenshots/phase15b1/after/) covers every analytical context at desktop, tablet, and mobile widths; [before images](dashboards/screenshots/phase15b1/before/) document the visual changes.

| 2025 retrospective evaluation | Observed historical demand |
|---|---|
| ![2025 executive overview showing airport and subway WAPE, actual versus predicted demand, and source comparisons](dashboards/screenshots/phase15b1/after/executive-overview-desktop.png) | ![Historical airport yellow-taxi trips shown as a separate observed time series](dashboards/screenshots/phase15b1/after/historical-demand-desktop.png) |

| Reliability by series | Retrospective holiday planning |
|---|---|
| ![Model reliability view with WAPE by target series and precise comparison tables](dashboards/screenshots/phase15b1/after/model-reliability-desktop.png) | ![Holiday planner with a demand-index chart and retrospective tier distribution](dashboards/screenshots/phase15b1/after/holiday-planner-desktop.png) |

Five static React/TypeScript pages cover executive results, airport trips, subway entries, model reliability and holiday planning. Controls select protocol, horizon, period, family, location, holiday, target dates and issue-feasibility audit mode. The app reads generated JSON only; there is no backend or credential. Taxi trips and station entries are never pooled into one demand total. [Design](docs/DASHBOARD_DESIGN.md) · [metric definitions](docs/DASHBOARD_METRIC_DEFINITIONS.md)

| Model comparison | Forecast miss audit |
|---|---|
| ![2024 validation comparison of seasonal baselines and selected models](reports/portfolio_figures/baseline_champion.png) | ![Rockefeller Center December 2025 forecast miss, showing prediction interval and observed entries](reports/portfolio_figures/rockefeller_forecast_miss.png) |

These figures are generated from the project reporting facts. The [case study](reports/NYC_HOLIDAYPULSE_CASE_STUDY.md) explains their denominators and limitations.

## Reproduce locally

For a lightweight dashboard check using committed public JSON, run `cd dashboards/app`, `npm ci`, `npm test`, `npm run build`, then `npm run test:e2e`. The browser suite serves the built output under the project base path. Run `python tests/check_dashboard_dist.py` from the repository root to audit the static artifact. No TLC download is needed for this path.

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
npm run build
npm run test:e2e
npm run dev
```

Open `http://127.0.0.1:5173/nyc-holidaypulse/`. To reconstruct the prerequisite reporting facts from source, follow the acquisition, feature, baseline, advanced-model, reliability and corrected reporting sequences in [the project plan](PROJECT_PLAN.md), [source validation](data/validation/PHASE2_VALIDATION_SUMMARY.md), [feature protocol](docs/FORECAST_ORIGIN_PROTOCOL.md), [baseline evaluation](reports/BASELINE_FORECAST_EVALUATION.md), [advanced evaluation](reports/ADVANCED_MODEL_EVALUATION.md) and [Phase 8 report](reports/PHASE8_FORECAST_PLANNING.md). The frozen policy JSON files and source manifests identify the intended run. [Reporting model](docs/REPORTING_DATA_MODEL.md) · [release checks](docs/PUBLICATION_READINESS.md)

## Quality and scope

Source checks cover schemas, daily coverage, joins, partial keys and lineage. Forecast checks enforce issue-time availability, frozen 2024 selection, 2025 eligibility and corrected interval bounds. The 2026 simulation adds row-level preflight, quality exclusions and matched-key comparisons; inherited 2026 intervals are unavailable. Python, frontend and browser tests plus deterministic export hashes support the release. [Phase 10 validation](data/validation/PHASE10_VALIDATION_SUMMARY.md) · [Phase 13 validation](data/validation/PHASE13_VALIDATION_SUMMARY.md)

The data do **not** measure airport passengers or tourists. Source publication lags are simulated; source vintages, real-time data freshness, independent calibration and operational impacts remain unverified. The 2025 holdout was previously inspected. No live future forecast is produced. The dashboard is not an official TLC or MTA product.

## Repository map

`src/` acquisition, engineering and modeling · `sql/` transformations · `tests/` checks · `docs/` contracts and audits · `reports/` findings and case study · `dashboards/app/` static browser app · `data/validation/` compact evidence. Raw records, generated Parquet, model binaries, caches and local dependencies are excluded from Git.

## License and attribution

Original project code is available under the [MIT license](LICENSE). The source datasets and third-party assets retain their publishers' terms; see [data and asset attribution](docs/DATA_AND_ASSET_ATTRIBUTION.md). No source-data license is implied by the project code license.
