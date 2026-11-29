# GitHub Pages deployment procedure

Expected project URL: `https://dhruvshah-dev.github.io/nyc-holidaypulse/`. This is a target, not a verified live dashboard.

The Vite base is `/nyc-holidaypulse/`. JSON requests use `import.meta.env.BASE_URL`, and the dashboard uses in-page state, so refreshes at the project root do not require server rewrites. The app is static and requires no backend or secret. `.github/workflows/dashboard-pages.yml` has only `workflow_dispatch`, `contents: read`, `pages: write`, and `id-token: write`. Its build precedes production browser tests and the allowlist audit precedes artifact upload. There is one Pages workflow.

After explicit **source publication** approval, review the staged file list and diff, confirm `main` still matches `origin/main`, then commit and push the reviewed Phase 15B source to `main`. Wait for both GitHub CI jobs to pass. This release gate does not authorize a commit or push.

Stage the reviewed files before requesting source-publication approval:

```powershell
git add -- .github/workflows/ci.yml .github/workflows/dashboard-pages.yml README.md PROJECT_PLAN.md docs/DASHBOARD_FILTER_BEHAVIOR.md docs/PHASE15B_DASHBOARD_RELEASE.md docs/GITHUB_PAGES_DEPLOYMENT.md docs/DASHBOARD_PRODUCTION_QA.md docs/PHASE15B_PERFORMANCE_RESULTS.md data/validation/PHASE15B_VALIDATION_SUMMARY.md reports/NYC_HOLIDAYPULSE_CASE_STUDY.md dashboards/app/package.json dashboards/app/package-lock.json dashboards/app/playwright.config.ts dashboards/app/e2e/dashboard.spec.ts dashboards/app/e2e/accessibility.spec.ts dashboards/app/src/App.tsx dashboards/app/src/Simulation.tsx dashboards/app/src/simulationMetrics.ts dashboards/app/src/simulationMetrics.test.ts dashboards/app/src/style.css dashboards/screenshots/phase15a1/2026-simulation-desktop.png dashboards/screenshots/phase15a1/2026-simulation-tablet.png dashboards/screenshots/phase15a1/2026-simulation-mobile.png tests/test_public_dashboard_contract.py tests/check_dashboard_dist.py
git diff --cached --check
git diff --cached --name-only
```

Only after explicit approval, if the staged content is unchanged:

```powershell
git fetch origin
git rev-parse HEAD
git rev-parse origin/main
git commit -m "Prepare Phase 15B dashboard release"
git push origin main
```

If the two `rev-parse` results differ, stop and re-evaluate before committing or pushing. After the approved push, fetch `origin`, confirm local `HEAD` equals `origin/main`, and verify both CI jobs on that commit before any Pages dispatch.

After separate **Pages deployment** approval, confirm the repository Pages source is GitHub Actions and dispatch **Dashboard Pages** from the reviewed commit in the GitHub Actions UI. The workflow uploads `dashboards/app/dist` and deploys it. Do not dispatch it from an unreviewed revision.

After deployment, independently open the target URL in desktop and mobile browsers. Check 2026 metrics, 2025 views, historical demand, prospective empty state, refresh, console, and failed requests. Record the final deployment URL and commit SHA. Only after separate **README URL** approval should the source/screenshot link be replaced with the verified public URL.

If Pages settings do not allow Actions deployment or the workflow lacks permission, stop and resolve that with the owner before retrying. No deployment was triggered by Phase 15B.
