# Phase 3 validation summary

Run date: 2026-11-25. The analysis used the local Phase 2 Parquet outputs. No source file was downloaded or changed.

## Results

- `python src/phase3_eda.py`: completed; generated 15 machine-readable CSV/JSON files and seven static figures.
- `python src/validate_eda.py`: passed input, calendar, aggregation, event, and correlation checks; 1,460 complete common dates.
- `python src/build_eda_notebooks.py`: executed all cells in three notebooks and saved outputs.
- `python -m pytest -q`: **66 passed, 0 failed** (64 prior phase tests plus 2 Phase 3 tests).
- Repeatability: reran `phase3_eda.run()` and compared SHA-256 hashes of all 15 CSV/JSON files; **15/15 byte-identical**.

## Reconciliation and coverage

The airport daily table has 5,844 unique keys; its 5,926 partition-grain rows sum exactly to every matching airport/date/direction target. All four accepted airport totals match Phase 2: JFK pickup 7,959,662; JFK drop-off 1,954,695; LGA pickup 4,980,368; LGA drop-off 1,967,221. The only partial keys are JFK and LGA drop-off on 2022-01-01. Their values remain in source totals and are excluded from complete-day summaries. All four MTA station series have 1,461 distinct dates with no duplicate station/date keys; their full-period totals are Grand Central 124,334,313, Herald Square 96,098,217, Rockefeller Center 47,150,064, and Times Square 173,133,291 estimated entries.

The calendar has 1,461 unique dates, correct 2022–2025 Thanksgiving dates, and only the three complete 54-day seasons. Full Christmas ±7 studies stop at 2024, while the complete Dec 23–26, 2025 core is preserved separately. Full New Year studies stop at Jan 2025. Every generated holiday index has at least three positive-denominator comparable days. Annual and monthly totals reconcile. Correlations use aligned complete-date pairs with sample sizes 1,452–1,460, depending on lag and daily percentage changes. Missing observations were not filled with zero.

## Exceptions and boundaries

The first combined validation run found only two comparable baseline dates for 2025 Christmas Day under a ±42-day search near the Dec 2025 data boundary. The comparison span was widened to ±56 days, and the incomplete 2025 Christmas ±7 window was excluded from full event-study summaries. The final run passed. The Phase 2 TLC exclusion rules, partial-day flags, MTA station IDs, and source caveats remain unchanged. No forecasting model, predictive feature table, operational forecast, or dashboard was created.
