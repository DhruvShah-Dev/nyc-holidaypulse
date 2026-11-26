# Project plan

## Phase boundary

Phase 1 established target design; Phase 2 acquired and validated historical TLC/MTA data; Phase 3 completed exploratory analysis; Phase 4 built origin-safe feature tables. Phase 5 fitted five simple baselines and froze a 2024-selected benchmark. Phase 6 trained advanced models and selected a policy on 2024 validation. Phase 7 added residual intervals and historical alert evaluation. Phase 8 audited prediction and label availability, versioned a corrected interval policy, and exported historical reporting and planning tables. Phase 9 built a static five-page dashboard. Phase 10 prepared the executive case study, verified metric manifest, portfolio figures, browser payload reduction, accessibility improvements and publication audit. The public repository release uses an MIT code license; the static dashboard workflow remains manual. See [case study](reports/NYC_HOLIDAYPULSE_CASE_STUDY.md), [architecture](docs/PROJECT_ARCHITECTURE.md), [readiness](docs/PUBLICATION_READINESS.md) and [Phase 10 validation](data/validation/PHASE10_VALIDATION_SUMMARY.md). No live operational forecast or Pages deployment exists.

## Decision for first model

Use four daily yellow taxi trip-count series: JFK pickup, JFK drop-off, LaGuardia pickup, and LaGuardia drop-off, plus four selected MTA station-entry series for separate or pooled experiments with explicit series identity. Train targets from 2022–2023, validate on 2024, and hold out 2025. Phase 4 fixes midnight New York origins, seven civil-day targets T through T+6, and source-specific availability. Study holiday windows November 15–January 7 but train on full years. The 2025–2026 New Year window is incomplete and not part of a 2025 holdout score by default.

## Phase 2 acquisition result

Four pilot TLC partitions passed read and schema checks, followed by all 48 yellow-taxi files for 2022–2025. URL, retrieval time, SHA-256, schema, row count, timestamp range, zone quality, and source-partition anomalies are recorded in the [manifest](data/source_manifest.json) and [TLC audit](docs/TLC_SCHEMA_AUDIT.md). Four MTA station-complex IDs were extracted for every day in 2022–2025; see [continuity audit](docs/MTA_STATION_CONTINUITY.md). Exact historical TLC release dates remain unknown; [forecast availability](docs/FORECAST_AVAILABILITY.md) defines an explicit assumed lag. Green and HVFHV expansion remains a later decision.

## Completed phases and release boundary

6. Advanced candidates and controlled ablations were compared with frozen benchmarks under both availability protocols.
7. Historical 80%/90% intervals, alerts and retrospective sensitivity were evaluated.
8. Reporting facts, corrected availability_v2 calibration, planning indicators and case studies were exported.
9. The static dashboard was built and locally tested.
10. Portfolio materials and release checks were prepared locally. The owner authorized public GitHub repository publication and MIT licensing. Pages deployment and external posting remain separate actions.

## Architecture

Use local Parquet partitions and DuckDB to filter/aggregate TLC records without loading full trip tables into pandas. Pull only filtered MTA station/day data through SoQL with pagination. Store compact daily features in Parquet and model inputs in DuckDB or pandas. PostgreSQL and cloud services are optional, not required by known scale.

## Open decisions

Yellow-only counts describe one service segment. An all-service airport total would require independently validating yellow, green, and HVFHV comparability and excluding standard FHV where fields/coverage are insufficient. No observed flight count, actual weather, or revised monthly airport count may enter a future-dated forecast as if it were known when issued.
