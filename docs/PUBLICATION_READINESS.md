# Publication readiness

**Repository release: ready for public GitHub publication.** The owner authorized a public repository, MIT code license and push to `main` on 25 November 2026. The analytical package is historical, and the dashboard workflow remains manually dispatched. A live GitHub Pages deployment is outside this repository release.

| Check | Result | Evidence |
|---|---|---|
| Accuracy and scope | Pass | [15-metric manifest](../reports/PORTFOLIO_METRICS.json) reconciles to reporting facts. The 6.36% eligible and 6.47% all-row station WAPE populations are distinct. |
| Case study and visuals | Pass | [Case study](../reports/NYC_HOLIDAYPULSE_CASE_STUDY.md), five generated portfolio figures and ten dashboard screenshots. |
| Data provenance | Pass | [Source audit](DATA_SOURCE_AUDIT.md), [source manifest](../data/source_manifest.json) and [attribution](DATA_AND_ASSET_ATTRIBUTION.md) name TLC and MTA sources. The [OPEN-NY terms](https://data.ny.gov/dataset/OPEN-NY-Terms-Of-Use/77gx-ii52) permit reuse subject to their conditions. |
| Code license | Pass | [MIT license](../LICENSE) for original project code; source datasets and third-party assets retain publisher terms. |
| Git boundary | Pass | Explicit staging allowlist; raw trip files, generated Parquet, model binaries, caches, `node_modules`, `dist` and local credentials excluded by [.gitignore](../.gitignore). |
| Data and model checks | Pass | [Phase 10 validation](../data/validation/PHASE10_VALIDATION_SUMMARY.md) records 96 Python tests, 62 reporting checks, 3 frontend unit tests and 4 browser tests. |
| Build and browser | Pass | Production Vite build and local preview smoke. Existing desktop and mobile captures illustrate all five pages. |
| Pages workflow | Configured | [Manual workflow](../.github/workflows/dashboard-pages.yml) installs, tests and builds the static app before deploying. It requires a separate dispatch and live verification. |
| Known limits | Disclosed | Simulated source delays, previously inspected 2025 test period, non-independent calibration, missing bounds and proxy target units are stated in the README and case study. |

## Public file scope

The repository includes original code, docs, notebooks, generated figures and screenshots, compact validation evidence, frozen policy files, and browser-ready historical aggregate/model-output JSON. It excludes raw monthly TLC Parquet and MTA hourly records. The browser snapshot is about 16.27 MB across six JSON files, including 13.58 MB for forecasts; it is required for a static build without a separate data-generation job. The snapshot contains aggregate target values and model results, not trip-level or hourly source records.

## Separate deployment step

The workflow is `workflow_dispatch` only. A GitHub Pages deployment, if requested, should use the GitHub Actions source, run the workflow, verify the live site and network assets, then add the verified dashboard URL to the README. No external portfolio or social post is part of this release.
