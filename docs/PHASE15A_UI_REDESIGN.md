# Phase 15A dashboard redesign

Phase 15A.1 adds a distinct 2026 Historical Simulation context, corrects matched-date and interval presentation, and loads a compact frozen Phase 13 reporting summary on the initial view. See [integration](PHASE15A1_DASHBOARD_INTEGRATION.md), [metric contract](2026_DASHBOARD_METRIC_CONTRACT.md), and [performance review](PHASE15A1_PERFORMANCE_REVIEW.md). The remainder of this page records the original Phase 15A design and validation state.

The React dashboard in `dashboards/app` now separates three analytical contexts: **Retrospective Evaluation**, **Historical Demand**, and **Prospective Forecasts**. The five original analysis views remain under retrospective evaluation. Prospective Forecasts shows an empty state because no genuinely issued forecast is present in the dashboard export. It never reads rehearsal or authorization-request directories.

## Audit and response

The prior dashboard put all filters in two dense rows, used small labels, showed placeholder text for executive WAPE, and gave the chart insufficient context about its demand unit. The family, airport, direction, and station controls could imply incompatible combinations. Historical observations and prospective status were not separate destinations. Tablet panels were narrow and mobile context navigation was initially clipped during review.

The executive page now opens with the transportation planning problem and eight-series scope, then separate airport and subway WAPE, forecast and historical interval coverage, a unit-labeled actual-versus-forecast chart, and concise interpretation. It does not sum taxi trips and subway entries. Airport and subway views retain their unit-specific charts and tables. Model Reliability retains the series, protocol, horizon, interval, and matched baseline comparisons. Holiday Planner retains relative-day demand and historical planning examples. Every page shares the same context and filter hierarchy.

The primary filter row contains protocol, horizon, period, target family where relevant, and holiday. More Filters exposes applicable target selectors, target-date range, interval display, and issue-feasibility audit mode. Entering a detail view resets mutually exclusive series selectors. Active nondefault filters are visible, reset restores the documented defaults, and date inputs constrain reverse ranges. The issue-feasible default and audit distinction remain explicit. Historical Demand selects one source before charting and uses only complete 2022–2025 observations; missing observations are not interpolated. The export has no verified 2026 observations.

## Visual review

The generated design concept is a visual reference for navy framing, warm chart surfaces, hierarchy, and transit accents. Its illustrative demand totals, model rankings, dates, and blended demand line were rejected because they do not match validated reporting data or compatible units. The final implementation uses code-native controls and Recharts with the frozen export. Desktop and mobile screenshots were reviewed against the concept for palette, navigation, hierarchy, cards, chart treatment, and responsive behavior. The tablet review led to single-column lower panels. See `dashboards/screenshots/phase15a/before` and `dashboards/screenshots/phase15a/after`.

## Remaining limits

The loaded dashboard is a historical portfolio analysis. Protocol B uses simulated source-release lags, not verified historical publication vintages. The 2025 holdout was previously inspected. Historical interval coverage does not guarantee future coverage. Dense daily lines on small screens can still require the interval toggle for a clearer point-forecast comparison. A fully automated WCAG audit was not part of this phase.

Future prospective integration should consume only a separately validated issuance registry and immutable issued forecast export, show issue timestamp, source vintage, target dates, feasibility status, and evaluation eligibility, and keep future predictions apart from retrospective error metrics. Do not derive the prospective screen from simulation artifacts.
