# Phase 4 validation summary

Run date: 2026-11-25. Phase 4 used only the existing Phase 2 daily TLC and MTA Parquet tables. No external history was downloaded, and no model was fitted or scored.

## Build and table counts

`python src/build_forecast_features.py` generated 1,461 calendar rows, 23,280 protocol/series/origin snapshots, and **81,480 rows per protocol**. There are 1,455 full seven-day issue dates, eight series, and seven horizons. The final issue is 2025-12-25, targeting through 2025-12-31. Both tables use the unique `(protocol, series_id, forecast_origin, horizon, target_date)` key.

| Target split | Rows per protocol | Target dates | Ineligible partial labels |
|---|---:|---|---:|
| Train | 40,712 | 2022-01-01–2023-12-31 | 2 |
| Validation | 20,496 | 2024-01-01–2024-12-31 | 0 |
| Test | 20,272 | 2025-01-01–2025-12-31 | 0 |

The split row counts include legitimate repeated target dates from distinct origin/horizon combinations. Some issues immediately before a year boundary contribute to two target splits. Split membership is based on target date.

## Missing history

| Feature | Protocol A null rows | Protocol B null rows |
|---|---:|---:|
| Last available value | 70 | 5,824 |
| Complete trailing 7-day mean | 406 | 5,992 |
| Complete trailing 28-day mean | 1,582 | 6,580 |
| Same-weekday median (minimum four observations) | 1,414 | 6,496 |
| Prior-year comparable-holiday median | 75,446 | 75,446 |

The comparable-holiday feature is null on ordinary dates and whenever no eligible prior-year event-relative day exists. In Protocol B, the first eligible TLC observations appear at issues on 2022-06-30 under the January-file +150-day assumption; the first eligible MTA observations appear 2022-01-29 under the separate 28-day assumption. No unavailable value is filled with zero. For a 2024-12-25 JFK pickup issue, Protocol B's last available date is 2024-06-30; all seven horizons share it. The analogous Times Square snapshot uses 2024-11-27.

## Checks and results

`python src/validate_forecast_features.py` passed checks of calendar dates, DST issue offsets, full-key uniqueness, seven-horizon date arithmetic, target-date split and fitting caps, source-level label/coverage reconciliation, partial TLC exclusion from history, unit/identity consistency, null handling, absence of future-fitted normalization columns, independent availability policies, and exact TLC assumed release cutoffs. Future observations were perturbed for TLC and MTA and neither protocol's earlier origin features changed. Masking the last recent observation moved Protocol A's last eligible date backward. Changing a TLC observation in an unpublished file left a pre-release origin unchanged but changed the origin at the assumed release boundary.

`python -m pytest -q` completed with **70 passed, 0 failed**: 66 existing tests plus four Phase 4 tests. A second build was compared by SHA-256 against the first: **6/6 generated Parquet/CSV/JSON outputs were byte-identical**. The six files are four Parquet tables, `feature_registry.csv`, and `split_manifest.json`. The manually maintained external registry is not part of that generated-output comparison.

## Unresolved availability facts

The 150-day TLC rule is a Phase 2 simulation assumption because historical original publication vintages are unavailable. The 28-day MTA rule is a separate scenario assumption; historical first-seen dates have not been verified. Current source revisions may differ from what was eventually known at an old issue time. The tables support leakage-controlled simulations under their declared policies, not a claim of exact historical operational replay. The target label is retained for later offline work and must never be selected as a predictor.
