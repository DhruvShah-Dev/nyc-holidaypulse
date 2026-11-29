# Phase 15B.1 local validation summary

Baseline: `e2bba87411f484ec46de70fc901598fdd9f65aab`. Browser plugin was unavailable; the repository's Playwright Chromium production suite was used against Vite preview under `/nyc-holidaypulse/`.

| Check | Result |
| --- | --- |
| Frontend unit tests (`npm.cmd test`) | 9 passed, 2 files |
| Production build (`npm.cmd run build`) | Passed; GitHub Pages base path retained |
| Production Chromium suite (`npm.cmd run test:e2e`) | 18 passed across 1440px desktop, 820px tablet, and 390px mobile |
| Automated WCAG 2/2.1 A/AA checks | Passed in all three browser projects for primary contexts |
| Repository Python suite (`python -m pytest -q`) | 193 passed |
| Static production artifact audit | Passed; 12 allowlisted files |
| Browser errors, refresh, assets, overflow | No page errors or failed asset requests in the production suite; no page-level horizontal overflow |
| Methodology keyboard behavior | Dialog focus, background inert, Escape close and focus return passed |
| 2026 missing reporting group | Fallback remained readable; no `NaN` or `Infinity` |
| Frozen data/model/policy/issuance files | No tracked changes under `data`, `models`, `src`, `config`, `reports`, or `dashboards/app/public` |

The 2026 reporting export still derives horizon-7 WAPE of **15.25%** (Protocol A airport), **8.68%** (A station), **18.82%** (B airport), and **9.07%** (B station). Its 2025 issue-feasible Protocol B comparison remains **8.67%** airport and **6.36%** station. These values were recalculated from `absolute_error_sum / actual_sum`, not inserted into application logic.

Screenshot sets: `dashboards/screenshots/phase15b1/before/` and `dashboards/screenshots/phase15b1/after/`, 24 images each. Reviewed the default 2026 desktop view and 2025 executive, reliability, and planner mobile views. The overview's story and interpretation blocks are removed; WAPE and interval coverage are visual. Narrow reliability and planner tables now scroll within their panels. The 2026 page remains dense because it retains all requested analytical comparisons and an exact matched table. Browser testing covers Chromium only; human review should inspect the full image set before deployment.

No prospective forecasts were approved or issued. No commit, push, or deployment was performed.
