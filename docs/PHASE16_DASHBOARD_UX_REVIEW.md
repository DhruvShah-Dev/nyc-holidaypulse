# Phase 16 dashboard UX review

## Baseline and change

The baseline 2026 view opened with four metric cards, two WAPE comparisons and protocol bars. Its first viewport did not show actual daily demand. Historical station charts could render empty because the valid station status was excluded. The horizon detail selector looked like a page-wide filter. The 2025 forecast chart could join a line across omitted dates. The existing technical details and navy/teal identity were useful and were retained.

The new first screen keeps four cards, then presents one clearly labeled observed-versus-predicted series. Under it are signed daily misses and observed historical holiday demand. The lower expert section preserves model comparisons, horizon results, monthly results, and coverage. A reader can now follow the quantity first, inspect exact daily values, then study model quality. The 2025 Model Reliability and Holiday Planner remain reachable through navigation.

The holiday explorer exposes three holidays, individual years, four airport flows or four stations, and raw observed demand or an observed index. The chart and table label incomplete windows. The year comparison excludes them. The index reference is printed alongside the chart. The 2025 Holiday Planner's separate predicted planning index is labeled and counts contributions.

## Visual review evidence

Baseline screenshots are in `dashboards/screenshots/phase16/before/`; final screenshots are in `dashboards/screenshots/phase16/after/`. Desktop, tablet and mobile captures include the 2026 landing screen, airport demand, subway demand, holiday explorer, and legacy expert views. The desktop and mobile full-page captures were inspected. The final layout keeps readable chart legends, unbroken mobile cards and tables, and no page-width clipping. The large desktop sidebar gap is inherited from the existing shell and is outside this targeted hierarchy change.

The first-load browser trace measures the new 2026 horizon-7 asset at about 80 KB transferred and the holiday asset at about 26 KB transferred. The original summary transfers about 4.7 KB. Only the selected horizon file is loaded. The older 13.6 MB 2025 forecast export remains context-specific and does not load on the 2026 entry screen.

## Limits and release review

The supplied historical export ends December 31, 2025; 2025 Christmas lacks the final day of its ±7 window, and 2022 New Year lacks the preceding seven days. The source does not provide genuine historical publication vintages. The local dashboard shows reconstructed historical forecasts. No 2026 interval bands exist. The current deployed dashboard could not be fetched through the available web tool, so the baseline comes from the tracked local Phase 15 screenshots and checked-in code.

Before release, review the local desktop and mobile screenshots and wording with a domain owner, then run the repository's normal manual publication gate. This phase stops at local implementation and validation.
