# Phase 11B validation summary

Phase 11B captured nine official TLC yellow files (January–September 2026), 33,579,399 rows / 578,826,498 bytes, plus 230,216 filtered MTA source rows through 2026-11-19. Raw files/responses are content-addressed and their manifests carry exact hashes and capture times. December 2025 was verified and reused for January 1 taxi drop-offs.

The canonical output has **2,388** rows: 1,096 taxi and 1,292 station. Eligible labels: 1,092 taxi and 1,279 station. Four October 1 taxi rows have null demand. Nine station-days have missing hours and four fall DST station-days are ambiguous. Thanksgiving November 26 actuals remain unavailable.

`python src/validate_2026_targets.py`: **80 passed, 0 failed**. Checks cover exact source inventory, immutable object hashes, Parquet footers, source page counts, target lineage, boundary partitions, DST hour lengths, station IDs, missing/zero distinction, canonical keys/units/eligibility, Thanksgiving status, and frozen artifact hashes. The full repository suite passed **107 tests**. `tests/test_phase11b_contract.py` adds synthetic adjacent-partition and DST cases. A second build produced byte-identical hashes for all five derived Parquet outputs; see `phase11b_determinism.json`. See `phase11b_validation.json` for each assertion.

Limitations: the official yellow dictionary does not explain `request_source`; TLC has no proven unique trip ID in these files; MTA clock labels cannot disambiguate the repeated fall hour; observed hourly coverage does not certify fare/payment completeness; original publisher release times are unknown. No forecasts, training runs, dashboard edits, commits or deployments were made.
