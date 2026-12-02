# Phase 16 local validation summary

## Data and reconciliation

`python src/export_phase16_demand.py` generated seven horizon-specific 2026 assets (35,840 selected rows total; 5,072 horizon-7 rows, 4,642 scored) and 1,440 historical holiday calendar rows. The seven daily files total 5,422,780 bytes uncompressed; the default horizon-7 file is 767,406 bytes. The holiday file is 124,200 bytes. Regeneration of all eight files was SHA-256 identical on a second run.

The exact selected Track A policy was checked by protocol, series, forecast origin, horizon and target date. No duplicate selected keys exist. The export test compared actual, prediction, label eligibility, evaluation status, and selected model back to frozen Phase 13 rows on each exact key. For horizon 7, the four WAPE values reconcile to 15.25% and 8.68% under Protocol A, and 18.82% and 9.07% under Protocol B (airport and station respectively). Scored rows are the only forecast points. Ineligible source observations are null in the public chart. No 2026 interval fields or prospective issuance fields are present.

The observed holiday asset has 1,200 rows in complete ±7-day windows and 240 rows in incomplete windows. The 2022 New Year and 2025 Christmas windows are incomplete at the historical source boundaries. The index has 1,312 non-null daily values; missing eight-week references produce null indices. Unit tests verify the denominator and completeness flags. The 2025 predicted planning index remains a separate diagnostic and now reports its included years, contribution counts, and record-level denominator rule.

The Phase 12 frozen manifest was verified: 95 entries, zero missing, zero mismatched. The Phase 13 policy and prediction hashes match `validation_checks.json`. No frozen source, prediction, observation, policy, or prospective issuance file was modified.

## Tests and build

| Check | Result |
| --- | --- |
| Full Python suite | 195 passed |
| Phase 16 exact-join, WAPE and holiday export tests after final export | 2 passed |
| Public dashboard and Phase 15/16 contract tests | 8 passed |
| Frontend Vitest | 13 passed |
| Production TypeScript and Vite build | Passed |
| Static deployment file allowlist | 20 files, passed |
| Chromium desktop, tablet and mobile Playwright | 21 passed |
| Axe accessibility checks in the browser suite | Passed in all three viewport projects |
| `git diff --check` | Passed |

The browser checks cover context reset, protocol and family filters, horizon selection, month and series selection, holiday/year/index selection, 2025 expert views, prospective empty state, missing export groups, no NaN/Infinity, no horizontal page overflow, and runtime console/page errors. The daily table exposes exact chart values to keyboard users. The methodology dialog still returns focus on close. Tooltips give the selected day's observed, predicted and absolute-error values.

## Visual and performance review

Before screenshots: `dashboards/screenshots/phase16/before/` (12 tracked-baseline copies). After screenshots: `dashboards/screenshots/phase16/after/` (30 local captures, including landing, airport, subway, holiday and reliability views at desktop, tablet and mobile widths). Desktop and mobile full-page outputs were opened and inspected. The final images show readable first-screen hierarchy, chart units, zero reference on the error chart, separate holiday controls, and no mobile clipping. The inherited sidebar spacing and dense lower expert panels remain visible.

In the Playwright production preview, the initial 2026 view transferred about 4.7 KB for `simulation_2026.json`, 79.9 KB for the horizon-7 daily asset, and 26.3 KB for the holiday asset: about 110.9 KB of reporting JSON. The 13.6 MB 2025 forecast file was absent from the initial request list. The measured first summary visibility was 1.59–1.74 seconds across the three concurrent viewport runs. Only one 2026 horizon file loads at a time. These are local concurrent-run measurements, not public network or Core Web Vitals results.

## Limits and next release gate

The dashboard cannot establish genuine issue-time 2026 forecast skill because the available source vintages are reconstructed. Historical observations end in 2025. No 2026 prediction intervals are validated. The public site could not be fetched through the available web tool for a live comparison; tracked Phase 15 screenshots provide the baseline. The existing 2025 export remains large and is loaded only on entry to its context. The local implementation is ready for stakeholder visual and wording review before a separate manual release decision. No commit, push, deployment, or prospective issuance action was performed.
