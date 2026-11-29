# Phase 15B dashboard release gate

Status: **prepared locally; publication requires owner approval**. Branch `main` was clean and matched fetched `origin/main` at `83d6e91` before this phase. Changes are uncommitted. Neither Pages settings nor a public URL were changed.

## Scope completed

- The 2026 view validates its reporting schema and treats missing or zero-denominator metric groups as unavailable. Remaining valid charts and benchmark rows render.
- The matched benchmark table is labeled as a fixed all-horizon comparison. It does not respond to the horizon-detail filter.
- Production browser tests now serve Vite `dist` at `/nyc-holidaypulse/`. Desktop, tablet, mobile, refresh, context navigation, reset, keyboard, and missing-group behavior are covered.
- A read-only CI workflow checks public Python contracts, frontend units, the TypeScript build, the artifact allowlist, and Chromium browser behavior. The separate Pages workflow remains manual.
- README first screen and Phase 15A.1 screenshots were updated to foreground the historical simulation and its limitations.

## Release evidence

See [production QA](DASHBOARD_PRODUCTION_QA.md), [performance](PHASE15B_PERFORMANCE_RESULTS.md), [deployment steps](GITHUB_PAGES_DEPLOYMENT.md), and [validation summary](../data/validation/PHASE15B_VALIDATION_SUMMARY.md). The 2025 metric manifest and 2026 exported WAPE references reconcile; all five Phase 12 frozen hashes and three Phase 13 lineage hashes matched local files. No model or forecast artifact was regenerated.

Files changed: `.github/workflows/dashboard-pages.yml`, `README.md`, `PROJECT_PLAN.md`, `docs/DASHBOARD_FILTER_BEHAVIOR.md`, `reports/NYC_HOLIDAYPULSE_CASE_STUDY.md`, `dashboards/app/package.json`, `dashboards/app/package-lock.json`, `dashboards/app/playwright.config.ts`, `dashboards/app/e2e/dashboard.spec.ts`, `dashboards/app/src/App.tsx`, `dashboards/app/src/Simulation.tsx`, `dashboards/app/src/style.css`, and the refreshed Phase 15A.1 screenshots. Files added: `.github/workflows/ci.yml`, `dashboards/app/e2e/accessibility.spec.ts`, `dashboards/app/src/simulationMetrics.ts`, `dashboards/app/src/simulationMetrics.test.ts`, `tests/test_public_dashboard_contract.py`, `tests/check_dashboard_dist.py`, and the five Phase 15B release/QA/validation documents.

## Remaining gates

CI has not run on GitHub for these uncommitted changes. GitHub Pages repository settings and public-site behavior cannot be verified without owner-authorized publication. The main JavaScript bundle remains approximately 681 kB raw. The browser tests do not establish full WCAG compliance or a cross-browser guarantee.

The full Python suite passed locally (193 tests) with large frozen artifacts present. Public CI intentionally runs only dependency-free export and policy contracts; data-dependent reconciliation tests remain local-only and must report a skip when their artifacts are absent.

Owner approval is separate for (1) committing and pushing source, (2) running the manual Pages deployment, and (3) adding a verified live URL to README. No one approval implies another.
