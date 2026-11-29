# Phase 15B.1 visual-first dashboard redesign

## Scope

The redesign starts from release `e2bba87411f484ec46de70fc901598fdd9f65aab`. React, CSS, frontend tests, and documentation changed. Data exports, source snapshots, model artifacts, frozen predictions, forecasting policy, and issuance records were not edited.

## Before and after

Baseline production Chromium screenshots and revised screenshots are in `dashboards/screenshots/phase15b1/before/` and `dashboards/screenshots/phase15b1/after/`. Each set contains the default 2026 simulation, the five 2025 detail views, observed demand, and prospective empty state at 1440, 820, and 390 pixels.

The baseline placed a long banner before the first KPI, repeated historical caveats in chart captions, gave the overview an introduction and a text-only interpretation panel, and used full paragraphs for simulation coverage and source timing. The revised first viewport leads with compact scope, filters, metrics, and charts. The 2025 overview removes the story panel and uses WAPE and interval-coverage charts as supporting analysis. Model Reliability gains a series WAPE chart. Holiday Planner gains a tier-distribution chart. Detailed tables remain for auditability.

The revised 2026 baseline table says **“All horizons · matched forecast keys”** and explicitly states that Horizon detail does not filter it. The 2026 source timing assumptions and coverage lineage are expandable. The absence of validated 2026 intervals remains visible. Units and the retrospective/prospective distinction remain visible.

## Implementation

`src/Methodology.tsx` provides one dialog with data units, periods, protocol assumptions, horizons, metric definitions, intervals, baseline matching, holiday indicators, limitations, and repository documentation links. It traps keyboard focus, closes with Escape or a visible button, returns focus to the trigger, locks body scroll, and makes the background inert. WAPE and historical interval coverage have click and keyboard accessible help controls.

The Phase 15A navy, teal, warm-panel, Manrope, and DM Sans visual system is retained. Chart sizes and card spacing were tuned for desktop and narrow screens. Missing observations continue to render as gaps; no metrics are hardcoded in the UI.

## Visual review notes

The before/after screenshots show the largest reduction on the 2025 mobile overview: the long banner, story panel, and interpretation panel are gone, so KPIs and the actual-versus-forecast chart enter the scan earlier. The 2026 desktop view remains data dense because six analytical comparisons and the precise matched baseline table are required. The baseline table scrolls horizontally on narrow screens. The historical source choice is still a separate entry state before the chart.

## Deployment recommendation

Proceed to human visual review of the captured screenshots. No prospective forecast approval, issuance, commit, push, or deployment was performed.
