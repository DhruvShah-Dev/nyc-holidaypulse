# Phase 10 validation summary

**Local release check: 25 November 2026 (America/New_York). Verdict: checks passed; public repository release authorized.** The measurements below were recorded before the GitHub push.

## Analytical reconciliation

The [portfolio metric manifest](../../reports/PORTFOLIO_METRICS.json) was rebuilt directly from Phase 8 forecast and corrected interval Parquet, with independent pytest checks. Eight series divide into four airport yellow-taxi trip flows and four MTA station-entry complexes. Source date keys cover 2022-01-01 to 2025-12-31, with two partial early TLC drop-off keys. The forecast fact has 50,848 unique protocol/series/issue/horizon/target keys: 10,304 2024 validation and 40,544 2025 test rows. The 2025 grid has 147 issue-infeasible points and 336 missing 90% intervals.

| 2025 horizon 7 | Population | Rows | WAPE | 90% hits / available | Coverage |
|---|---|---:|---:|---:|---:|
| Protocol A airport | eligible | 1,460 | 10.1020% | 1,312 / 1,436 | 91.3649% |
| Protocol A station | eligible | 1,442 | 6.6464% | 1,312 / 1,436 | 91.3649% |
| Protocol B airport | eligible | 1,460 | 8.6697% | 1,277 / 1,436 | 88.9276% |
| Protocol B station | eligible | 1,436 | 6.3604% | 1,276 / 1,436 | 88.8579% |
| Protocol B station | all rows | 1,460 | 6.4663% | — | — |

The all-row 6.47% station score retains 24 issue-infeasible horizon-7 forecasts; the 6.36% score is the dashboard's default eligible population. Interval coverage uses only eligible rows with both bounds. The source policy is `availability_v2`. Thanksgiving 2025 is a complete evaluated ±7-day test window; the late-2025 Christmas/New Year full windows are incomplete across the test or source boundary. No point model or original Phase 7 artifact was altered.

## Executed checks

| Check | Result |
|---|---|
| `python -m pytest -q` | **96 passed, 0 failed, 0 skipped** |
| `python src/validate_forecast_reporting.py` | **62 passed, 0 failed** |
| `python src/build_dashboard_data.py` and focused Phase 9/10 tests | Export rebuilt; **6 passed**; metadata SHA-256, keys, bounds, eligibility and source policy reconciled |
| `python src/build_portfolio_assets.py` | 15 metric records and five figures regenerated; Thanksgiving station panel corrected and inspected |
| `npm ci` | Passed after stopping a local Vite preview process that had locked `esbuild.exe`; first attempt failed with Windows EPERM |
| `npm test` | **3 passed, 0 failed** after clean install |
| `npm run test:e2e` | **4 passed, 0 failed** on desktop and 390px mobile after clean install; five-page captures refreshed |
| `npm run build` | Passed; `/nyc-holidaypulse/` asset prefix in generated `dist/index.html` |
| Production Vite preview browser smoke | HTTP 200, no page errors, desktop/mobile default view and horizon change passed |
| `npm audit --audit-level=moderate` | **0 vulnerabilities** |
| Git ignore/secret/path audit | Raw and generated heavy files excluded; no candidate app asset contained local absolute paths or scanned credential patterns; no staged files or remote |

The 10 refreshed dashboard screenshots are in `dashboards/screenshots/`. Executive desktop/mobile and portfolio figures were visually inspected. The Playwright checks cover keyboard skip-link focus, page navigation, filters, methodology, loading completion and historical labeling. They do not constitute a full assistive-technology audit.

## Performance measurements

| Asset | Before raw | After raw |
|---|---:|---:|
| Forecast JSON | 20,172,317 B | 13,575,813 B |
| Historical JSON | 1,324,711 B | 623,512 B |
| Holiday JSON | 5,258,485 B | 1,964,756 B |
| Total six stable JSON files | ~26.86 MB | ~16.27 MB (**39.4% lower**) |
| Production JS bundle | 668.28 kB / ~192.4 kB gzip | 669.42 kB / 192.82 kB gzip |

The static preview transferred approximately **1.37 MB compressed** for six JSON files, including ~1.20 MB for the forecast asset. In two local production-preview passes, desktop first view took **1.17–2.18 s**, mobile **0.66–0.71 s** (same machine, warmed server/cache effects; no network throttling). Forecast JSON parse took **33–53 ms**, and unpacking the three packed tables took **97–131 ms** in those passes. Horizon selection completed in **36–71 ms**. Development-server runs took about 1.2–2.1 s after removing duplicate StrictMode fetches. Baseline browser render timing was not recorded, so no render-speed improvement is claimed. The JS bundle remains above Vite's advisory 500 kB threshold; further route splitting was deferred because the app is small and data payload reduction yielded the clearer benefit. Static hosting compression is host dependent; the measured transfer is from local Vite preview.

## Repository and publication boundary

At final audit, `git ls-files --others --exclude-standard` listed 183 candidate files. No files were staged. The largest candidate is the 13.58 MB browser forecast snapshot; other >1 MB candidates are the holiday snapshot and one existing EDA image. `data/raw`, heavy Parquet, model binaries, local environments, caches, `node_modules`, test results and `dist` are ignored. The small feature registries, split manifest and corrected v2 calibration policy are permitted by `.gitignore`. One Phase 8 hash registry contained local absolute paths; its paths were normalized to project-relative paths without changing hashes. No secret was found by targeted scans, though an exact staged-set scan remains part of release.

The [Pages workflow](../../.github/workflows/dashboard-pages.yml) is manual-only, uses `npm ci`, unit/browser tests, production build, `/nyc-holidaypulse/` base, `dist` artifact, `github-pages` environment and required token permissions. No remote Actions run or live Pages check was performed.

## Release decisions and limits

1. **Code license:** the owner selected MIT for original project code; [LICENSE](../../LICENSE) names Dhruv Shah. Source datasets and third-party assets retain their own terms.
2. **Derived-data reuse:** the [OPEN-NY Terms of Use](https://data.ny.gov/dataset/OPEN-NY-Terms-Of-Use/77gx-ii52) permit reuse subject to their conditions. The browser JSON contains daily aggregates and model outputs; raw source data remains excluded. See [attribution](../../docs/DATA_AND_ASSET_ATTRIBUTION.md).
3. **Publication boundary:** the owner authorized a public repository and direct push to `main`. The Pages workflow remains manual; no live deployment or external post is claimed in this validation snapshot.

Method limits remain: assumed source-publication lags, no historical vintages, previously inspected 2025, calibration using the model-selection year, station threshold drift, proxy target units and no live forecasting or measured operational benefit. [Readiness checklist](../../docs/PUBLICATION_READINESS.md)
