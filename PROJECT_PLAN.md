# Project plan

## Phase 14B — November 27, 2026

An actual-clock, non-issued issuer rehearsal validates source/model/feature lineage, row preflight, complete daily next-day horizon dates, points and an atomic checksum package. In Phase 14B, genuine `issue` was disabled; Phase 14C subsequently added a gated issue path. The Phase 14A 09:00 same-day proposal is replaced for complete-day prospective use by the versioned `prospective_next_full_day_v1` convention; historical midnight simulation is unchanged. Intervals remain unavailable. See `docs/PROSPECTIVE_ISSUANCE_PROTOCOL.md`, `docs/PROSPECTIVE_DATA_FRESHNESS_POLICY.md` and `data/validation/PHASE14B_VALIDATION_SUMMARY.md`. The first genuine issue requires explicit owner authorization. No dashboard publication, schedule or issued forecast was created.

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

## 2026 extension: Phase 11A audit and proposed Phase 11B

**Phase 11A completed 2026-11-27:** audited the official 2026 TLC/MTA source snapshot, reviewed existing cleaning, station-day quality, canonical target schema, issue-time validity and repeated-label training design. The audit found nine accessible 2026 yellow partitions through September, MTA observations through November 19, and no Thanksgiving November 26 actuals. See [source audit](docs/2026_DATA_SOURCE_AUDIT.md), [cleaning rules](docs/2026_TLC_CLEANING_RULES.md), [MTA contract](docs/2026_MTA_QUALITY_CONTRACT.md), [target schema](docs/2026_CANONICAL_TARGET_SCHEMA.md), [forecast validity](docs/2026_FORECAST_VALIDITY_AUDIT.md), [evaluation design](docs/2026_EVALUATION_DESIGN.md), [roadmap](docs/2026_IMPLEMENTATION_ROADMAP.md) and [validation](data/validation/PHASE11A_VALIDATION_SUMMARY.md). This phase did not ingest full 2026 data, retrain or publish forecasts.

**Phase 11B scope was authorized and completed November 27, 2026:** immutable 2026 source snapshots, row-level profiles, v2026 daily targets and source-aware quality gates. The original roadmap also listed issue-time repair, repeated-label training sensitivity and forecasting work; those items were outside the authorized data-engineering scope and remain for Phase 12 or later. The ordered implementation and holiday issue dates are in the roadmap.


## 2026 extension: Phase 11B data acquisition and transformation

**Completed November 27, 2026:** captured the nine verified 2026 TLC files and bounded MTA station-hour responses through November 19; produced 2,388 versioned canonical rows with source lineage and quality gates. See [ingestion](docs/2026_INGESTION_AND_TRANSFORMATION.md), [quality](docs/2026_DATA_QUALITY_REPORT.md), [coverage](docs/2026_TARGET_COVERAGE.md), [compatibility](docs/2026_CROSS_YEAR_COMPATIBILITY.md) and [validation](data/validation/PHASE11B_VALIDATION_SUMMARY.md). Phase 12 forecasting-validity work requires separate authorization.

## 2026 extension: Phase 12 forecast integrity

**Completed November 27, 2026:** added a versioned artifact contract and fail-closed issue preflight, recomputed the frozen 2025 boundary defects, verified 2026 source checksums and target eligibility, and documented the next repair/readiness gates. See [artifact contract](docs/FORECAST_ARTIFACT_CONTRACT.md), [preflight](docs/FORECAST_ISSUE_PREFLIGHT.md), [boundary audit](docs/2025_BOUNDARY_FORECAST_AUDIT.md), [2026 provenance](docs/2026_SOURCE_PROVENANCE_REVIEW.md), [readiness](docs/2026_MODEL_READINESS.md) and [validation](data/validation/PHASE12_VALIDATION_SUMMARY.md). No model was trained, no forecast was generated, and no frozen policy or target was changed. Phase 13 requires separate authorization.
# Phase 13 update — November 27, 2026

The 2026 historical-simulation evaluation is implemented in `data/forecasts/evaluation_2026/v1/` under a policy frozen before scoring. The original Phase 5/6 champion and benchmark policies and all 2025 outputs remain unchanged. Track A scores saved estimators and frozen deterministic rules; a separate hypothetical January 2026 refit and target-date weighting sensitivity are exploratory. See `reports/2026_FORECAST_GENERALIZATION.md` and `docs/2026_FORECAST_EVALUATION_PROTOCOL.md`. The prospective dry run is blocked by missing real issue-time model/feature lineage; no future forecast was issued. Phase 14 should establish actual captured snapshots, timestamped fits, immutable model/preprocessing manifests, eligible calibration if used, and a successful real prospective preflight before any December 19 opportunity.

## Phase 14A update — November 27, 2026

A separate `prospective_policy_v1` and actual-snapshot pipeline now verify archived source bytes, assemble quality-gated labels, fit a timestamped simple point model, create issue-time features, and run the Phase 12 preflight at a proposed 09:00 New York issue. The development-selected rule uses the latest eligible same-weekday observation, with a train-only weekday median fallback. The dry run records no issued forecast. Intervals remain unavailable. See [architecture](docs/PROSPECTIVE_FORECAST_ARCHITECTURE.md), [refit policy](docs/PROSPECTIVE_MODEL_REFIT_POLICY.md), [runbook](docs/DECEMBER_2026_FORECAST_RUNBOOK.md), and [validation](data/validation/PHASE14A_VALIDATION_SUMMARY.md). No Phase 14B issuance or scheduling is authorized.

## Phase 14C — authorized prospective issuer

Implemented local owner approval, exact dependency checks, actual-clock issue code path, immutable issued package, SQLite single-use ledger and orphan recovery. Isolated tests exercise genuine issuance using synthetic data only. The first genuine forecast remains an explicit owner action; Phase 14C did not issue, publish, deploy, schedule, commit or push. See `docs/PROSPECTIVE_OWNER_AUTHORIZATION.md` and `data/validation/PHASE14C_VALIDATION_SUMMARY.md`.

## Phase 15A.1 — dashboard integration

The dashboard now separates 2025 evaluation and frozen 2026 historical simulation. A compact, lineage-recorded Phase 13 reporting export powers the 2026 view; 2025 forecast rows load on demand. Historical matched-date coverage and single-series interval presentation were corrected. The local Phase 14C issuer implementation and its isolated tests are outside this dashboard release; no genuine issue was confirmed at the last Phase 14D boundary, and the local read-only registry check found no issuance ledger or issued package. A real issue still requires explicit owner approval. See `docs/PHASE15A1_DASHBOARD_INTEGRATION.md`, `docs/2026_DASHBOARD_METRIC_CONTRACT.md`, `docs/PHASE15A1_PERFORMANCE_REVIEW.md` and `data/validation/PHASE15A1_VALIDATION_SUMMARY.md`. No issuance, publication or deployment was performed in Phase 15A.1.

# Phase 15B release gate (2026-11-29)

The production dashboard release candidate is prepared locally. CI, production-preview tests, static artifact audit, and release documents are in place. Publication remains owner gated: review and authorize source push, then separately authorize a manual GitHub Pages deployment, then independently verify the URL before adding it to README. See [Phase 15B release readiness](docs/PHASE15B_DASHBOARD_RELEASE.md) and [deployment procedure](docs/GITHUB_PAGES_DEPLOYMENT.md).
