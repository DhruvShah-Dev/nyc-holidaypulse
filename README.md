# NYC HolidayPulse — Holiday Transportation Demand Forecasting & Intelligence

[![MIT License](https://img.shields.io/badge/code%20license-MIT-blue.svg)](LICENSE) [![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](requirements.txt) [![React](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)](dashboards/app/package.json) [![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)](dashboards/app/package.json)

**How accurately can public data anticipate NYC holiday transportation demand?** NYC HolidayPulse tracks four airport yellow-taxi trip flows and four estimated subway station-entry series. It now displays one verified, manually issued seven-day point forecast alongside separate historical evaluations. The 2025 issue-feasible Protocol B horizon-7 WAPE was **8.67% for airport trips** and **6.36% for station entries**. The frozen 2026 historical simulation scored **18.82%** and **9.07%** under the same protocol. These are retrospective results for different source populations and demand units; they do not measure the accuracy of the newly issued forecast. Daily issuance is not automated.

**Explore:** [Public dashboard](https://dhruvshah-dev.github.io/nyc-holidaypulse/) · [Issued public snapshot](https://github.com/DhruvShah-Dev/nyc-holidaypulse/blob/forecast-data/prospective_latest.json) · [Dashboard source](dashboards/app/) · [2026 generalization report](reports/2026_FORECAST_GENERALIZATION.md) · [2025 verified metrics](reports/PORTFOLIO_METRICS.json)

**Tags:** `transportation-analytics` · `time-series-forecasting` · `holiday-demand` · `nyc-open-data` · `forecast-reliability` · `data-visualization`

![NYC HolidayPulse verified manual issue for JFK yellow-taxi pickups, with seven dated point forecasts and a table of values.](dashboards/screenshots/phase16/after/prospective-issued-desktop.png)

<p align="center"><em>Manual issue from December 2, 2026, forecasting December 3–9. This dated screenshot is not evidence of an ongoing daily service.</em></p>

## At a glance

| Scope | Design | Release |
|---|---|---|
| 8 daily series: 4 airport taxi flows and 4 subway station complexes | 7 next-full-day horizons; manual issue after 09:00 New York time | Verified, static public point-forecast snapshot; no scheduled refresh |
| Original: 2022–2023 training, 2024 validation, 2025 test | Protocol A timely-feed scenario; Protocol B simulated source delays | Separate 2025 evaluation, 2026 historical simulation, and prospective issue |

## What the evidence says

- On issue-feasible 2025 **horizon-7 Protocol B** forecasts, WAPE was **8.67%** for airport taxi trips (1,460 rows) and **6.36%** for station entries (1,436 rows). The earlier **6.47%** station figure includes 24 issue-infeasible rows. [Verified metric manifest](reports/PORTFOLIO_METRICS.json)
- Corrected 90% intervals contained 1,277/1,436 airport and 1,276/1,436 station outcomes in that view: **88.93%** and **88.86%** empirical coverage. Nominal coverage is not a guarantee.
- 2024 validation retained seasonal baselines for all airport series under both protocols; advanced models were chosen for seven station/protocol combinations. The 2025 holdout had been inspected before final model reporting. [Model evaluation](reports/ADVANCED_MODEL_EVALUATION.md)
- Rockefeller Center's 2025-12-04 Protocol A forecast missed sharply: **24,924 predicted** versus **66,770 observed** entries, outside the 16,764–33,084 corrected interval. [Case study](reports/NYC_HOLIDAYPULSE_CASE_STUDY.md)

## 2026 historical simulation

The Phase 5/6 selected policy was frozen before scoring verified 2026 targets. This is an **out-of-time historical simulation using source files captured on November 27, 2026 and explicit availability assumptions**. It is not a blind or prospective test. Complete TLC airport labels end September 30; eligible MTA station labels reach November 19, with declared missing-hour and ambiguous DST days excluded. The original 2025 outputs and policy remain unchanged. [Evaluation protocol](docs/2026_FORECAST_EVALUATION_PROTOCOL.md) · [Full report](reports/2026_FORECAST_GENERALIZATION.md)

At the primary horizon 7, the saved policy's WAPE is **15.25% for airport trips and 8.68% for station entries under Protocol A**, versus **18.82% and 9.07% under Protocol B**. These are separate demand units. Several frozen simple station benchmarks outperform the saved advanced models on matched forecast keys; the 2026 results did not reselect the champion policy. A hypothetical January 2026 refit and target-date weighting sensitivity are reported separately. These historical simulations and rehearsals are not prospective evidence.

The retrospective evaluation and simulation remain distinct from the prospective issue. Their WAPE and interval results are **not** prospective accuracy scores. The manual issue described below is the first ledger-committed forecast; its outcomes have not yet been scored.

| Frozen policy by protocol | Selected station models versus frozen benchmarks |
|---|---|
| ![Horizon-7 2026 historical-simulation WAPE for airport taxi trips and station entries under Protocols A and B](reports/portfolio_figures/phase13_protocol_wape.png) | ![Matched-key 2026 station forecast WAPE for the frozen selected policy and seasonal benchmarks](reports/portfolio_figures/phase13_matched_benchmarks.png) |

The benchmark chart uses exact matched issue/target keys. Station 225's Protocol B B4 benchmark follows a later monthly fitting schedule than the saved estimator. The figures can be regenerated with `python src/build_phase13_figures.py` after rebuilding the versioned Phase 13 evaluation files.

## Current prospective issue

Issue `issue-d5d23c554b16474a8a8835d34496bfa1` was committed on **December 2, 2026 at 12:55 PM New York time** through the owner-approved manual exact-hash path. Its 56 rows cover December 3–9 for all eight series. Taxi forecasts count recorded yellow-taxi trips; station forecasts estimate entries. These are **point forecasts only**, with no validated prediction intervals or prospective accuracy score. At issue time, the latest complete taxi day was September 30 (63 days old) and the latest complete station day was November 19 (13 days old). The dashboard retains this verified issue when a new one is unavailable, marks it overdue after the next issue window, and hides dates once they are no longer future dates. [Issue and backup procedure](docs/ROLLING_PROSPECTIVE_OPERATIONS.md)

| Desktop issued view | Mobile issued view |
|---|---|
| ![JFK pickup point forecasts for December 3–9, 2026, with the manual issue time, seven values, and source freshness](dashboards/screenshots/phase16/after/prospective-issued-desktop.png) | ![Mobile view of the same seven JFK pickup forecasts and dated values](dashboards/screenshots/phase16/after/prospective-issued-mobile.png) |

## Method and data

The original evaluation source period is **2022-01-01 through 2025-12-31**; the separate 2026 extension uses verified targets through September for TLC and November 19 for MTA. [NYC TLC yellow-taxi Parquet](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) supplies JFK and LaGuardia pickup/drop-off trip counts; [MTA 2020–2024](https://data.ny.gov/d/wujg-7c2s) and [MTA beginning 2025](https://data.ny.gov/d/5wq4-mkjj) hourly ridership supply daily entries for Rockefeller Center, Herald Square, Grand Central and Times Square complexes. DuckDB aggregates monthly TLC partitions; paginated SoQL queries collect station data. BTS, NOAA and Port Authority sources were investigated but **not** final predictors.

At each midnight New York issue, seven civil-date horizons use known-ahead calendar features and availability-safe demand history. Protocol **A** assumes a hypothetical timely feed. Protocol **B** simulates TLC month-end +150 days and MTA +28 days; these are assumed delays, not recovered publication vintages. Frozen seasonal baselines are compared with ElasticNet, histogram gradient boosting and LightGBM candidates using 2024 validation. Corrected residual intervals and planning indicators are evaluated retrospectively. [Architecture](docs/PROJECT_ARCHITECTURE.md) · [leakage controls](docs/LEAKAGE_RISK_REGISTER.md)

## Dashboard

The dashboard separates observed historical demand, 2025 forecast evaluation, the frozen 2026 historical simulation, and the verified prospective issue. The initial simulation view loads a compact reporting export; 2025 row-level records load only when its evaluation is opened. [Integration](docs/PHASE15A1_DASHBOARD_INTEGRATION.md) · [metric contract](docs/2026_DASHBOARD_METRIC_CONTRACT.md) · [performance](docs/PHASE15A1_PERFORMANCE_REVIEW.md) · [design system](docs/PHASE15A_DESIGN_SYSTEM.md) · [validation](data/validation/PHASE15A1_VALIDATION_SUMMARY.md)

Phase 15B.1 reduces persistent dashboard prose, adds visual comparisons, and puts detailed definitions and limitations in an accessible Methodology drawer. The frozen evaluation and issuance data remain unchanged. [Redesign](docs/PHASE15B1_VISUAL_FIRST_REDESIGN.md) · [content hierarchy](docs/DASHBOARD_CONTENT_HIERARCHY.md) · [validation](data/validation/PHASE15B1_VALIDATION_SUMMARY.md)

Phase 16's 2026 entry view leads with frozen selected-policy daily observed versus predicted demand, signed daily error, and observed 2022–2025 holiday windows. The expert comparisons remain below. [Storytelling and sources](docs/PHASE16_DEMAND_STORYTELLING.md) · [visual metric contract](docs/PHASE16_VISUAL_METRIC_CONTRACT.md) · [UX review](docs/PHASE16_DASHBOARD_UX_REVIEW.md) · [local validation](data/validation/PHASE16_VALIDATION_SUMMARY.md) · [before screenshots](dashboards/screenshots/phase16/before/) · [after screenshots](dashboards/screenshots/phase16/after/)

The current public forecast is manually issued and published as a checked snapshot from the dedicated `forecast-data` branch. Source capture, refitting, bounded daily service authorization, ledger backup, and automated publication code are present but **not operating as a scheduled service**. The public view shows issued-at time, seven future dates, source freshness, and stale status; historical scores remain retrospective. [Operations and future automation](docs/ROLLING_PROSPECTIVE_OPERATIONS.md)

The current dashboard leads with KPIs, actual-versus-forecast demand, source-level accuracy, and interval coverage. The Methodology drawer holds definitions and limitations. The [complete Phase 15B.1 screenshot set](dashboards/screenshots/phase15b1/after/) covers every analytical context at desktop, tablet, and mobile widths; [before images](dashboards/screenshots/phase15b1/before/) document the visual changes.

| 2025 retrospective evaluation | Observed historical demand |
|---|---|
| ![2025 executive overview showing airport and subway WAPE, actual versus predicted demand, and source comparisons](dashboards/screenshots/phase15b1/after/executive-overview-desktop.png) | ![Historical airport yellow-taxi trips shown as a separate observed time series](dashboards/screenshots/phase15b1/after/historical-demand-desktop.png) |

| Reliability by series | Retrospective holiday planning |
|---|---|
| ![Model reliability view with WAPE by target series and precise comparison tables](dashboards/screenshots/phase15b1/after/model-reliability-desktop.png) | ![Holiday planner with a demand-index chart and retrospective tier distribution](dashboards/screenshots/phase15b1/after/holiday-planner-desktop.png) |

Five retrospective React/TypeScript views cover executive results, airport trips, subway entries, model reliability and holiday planning; the separate prospective view reads a verified issued snapshot. Controls select protocol, horizon, period, family, location, holiday, target dates and issue-feasibility audit mode. The app reads public JSON only; there is no backend or credential. Taxi trips and station entries are never pooled into one demand total. [Design](docs/DASHBOARD_DESIGN.md) · [metric definitions](docs/DASHBOARD_METRIC_DEFINITIONS.md)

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
