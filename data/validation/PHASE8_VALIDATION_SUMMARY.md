# Phase 8 validation summary

Run date: 2026-11-25. The reporting build uses the saved Phase 2 daily targets, frozen Phase 6 selected-champion forecasts and Phase 7 threshold policy. It does not retrain, reselect or issue a future forecast.

## Mandatory calibration availability audit

The observation audit includes 54,544 candidate rows across the two calibration phases and records protocol, source, required TLC partitions, target and issue dates, assumed label release, calibration freeze, selected model fit and training cutoff, actual, prediction, absolute residual and eligibility. Protocol B correctly excludes late-2024 TLC labels: July 31 is the last eligible TLC target at the January 1, 2025 freeze; August 1 onward is ineligible. Across all sources, 5,040 B candidate forecast residual rows fail the locked-phase label-release cutoff.

The original Phase 7 policy nevertheless included 147 2024 station residual rows per phase whose model fit was after issue (63 A, 84 B); 45 per phase also had a training cutoff after issue. V2 excludes them, reducing the diagnostic sample from 13,552 to 13,405 and locked sample from 35,952 to 35,805. The 147 analogous frozen 2025 point rows are marked `point_issue_feasible=false` and retain null intervals. The corrected policy keeps the predeclared interval method and original Phase 7 artifacts remain intact. Row-level audit and v1/v2 interval/alert changes are saved separately.

## Reconciliation and checks

`src/validate_forecast_reporting.py` checks the eight series, both protocols, full-key uniqueness and horizon arithmetic; source actuals and frozen point preservation; interval joins, nesting and missingness; calibration prediction/label availability and late-TLC regression; actual error and WAPE formulas; sampled origin-specific reference denominators; tiers, review counts and frequencies; true holiday dates and incomplete windows; no fact-row multiplication; and model/policy hashes. `tests/test_phase8.py` adds regressions for late TLC labels, future-fit calibration residuals, retained early test points, versioned bounds and holiday case studies. The full repository suite most recently passed **89 tests** after these Phase 8 tests were added.

Final run: `python src/validate_forecast_reporting.py` **62 checks passed, 0 failed**; `python -m pytest -q tests/test_phase8.py` **5 passed, 0 failed**. The complete repository suite was run earlier in the phase with **89 passed, 0 failed**. A second build from unchanged inputs produced byte-identical SHA-256 hashes for all **26** reporting, corrected-reliability and audit outputs listed in `phase8_determinism_hashes.json`.

The reporting layer uses horizon 7 for one-per-target-date business summaries, while separate horizon tables retain the full forecast grid. All 2025 selected champion rows have a saved point; 40,208 of 40,544 have an available corrected interval. Missing bounds remain null. The 2025–26 New Year and full seasonal windows are flagged incomplete, never counted as complete 2025 test events.

## Limits

Protocol A is a hypothetical timely-feed scenario; Protocol B uses assumed TLC +150-day and MTA +28-day release lags, not verified historical source vintages. The corrected residual pool still overlaps the 2024 model-selection year. Empirical coverage and review precision/recall are retrospective descriptions, not guarantees. The 147 issue-infeasible point rows are retained only for historical reconciliation.
