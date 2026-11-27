# Canonical eight-series target contract, proposed v2026.1

Write future outputs only to `data/processed/v2026/`, with immutable source snapshots and a schema/rule version in each manifest. Grain and unique key are `(source_snapshot_version, series_id, service_date)`; a publication view may select exactly one accepted snapshot per `(series_id, service_date)` and must record the selection policy. Never overwrite `data/processed/*.parquet` or refit the existing 2022–2025 artifacts during Phase 11A.

| Field | Type / contract |
|---|---|
| `schema_version`, `rule_version`, `source_snapshot_version` | nonempty version strings; snapshot identifies immutable source bytes/response set |
| `series_id` | one of `jfk_pickup`, `jfk_dropoff`, `lga_pickup`, `lga_dropoff`, `mta_225`, `mta_607`, `mta_610`, `mta_611` |
| `service_date` | New York civil `date`, never a UTC date key |
| `source_family` | `TLC_YELLOW` or `MTA_SUBWAY` |
| `location_id` | TLC zone `132`/`138` or MTA complex `225`/`607`/`610`/`611`; retain original family-specific ID type |
| `direction` | `pickup`/`dropoff` for TLC; `entry` for MTA |
| `observed_demand` | nullable nonnegative numeric; taxi integer count, MTA estimated entries may be numeric/decimal |
| `target_unit` | `recorded_yellow_taxi_trips` or `estimated_subway_entries`; never aggregate across units |
| `source_dataset_id`, `source_partitions_or_query_ids` | exact TLC filename(s) or MTA dataset/query/page IDs; nonempty when observed |
| `source_checksum_set` | SHA-256 for every required raw object/response; versioned array/map, not a single ambiguous digest |
| `retrieved_at_utc` | UTC timestamp of the snapshot; distinct from source event date |
| `source_availability_evidence` | structured `{kind, first_seen_at_utc, last_modified_at_utc, assumption_policy, evidence_uri}`; unknown stays null |
| `quality_flags`, `quality_status`, `coverage_status`, `label_eligible` | explicit quality outcome; no implied eligibility from row presence |
| `required_source_partitions`, `observed_source_partitions` | TLC boundary coverage; MTA query/page coverage analogues |
| `lineage_manifest_sha256` | digest of row/partition contribution and excluded-row audit manifest |

**Invariants:** eight known series; unique snapshot-series-day keys; unit tied to source family; TLC direction limited to pickup/dropoff and MTA to entry; location IDs fixed per series; nonnegative value when present; `label_eligible` implies accepted quality and required source coverage; no target date beyond verified source coverage. A complete monthly file only establishes partition availability, not all trip reporting. A full MTA hourly grid is an analyst classification, not a publisher guarantee.

For analysis, expose a read-only compatibility view joining historical and selected v2026 rows by aligned fields. Keep a `historical_legacy` versus `v2026.1` rule marker and compare overlap before pooled fitting. Existing model IDs, fit files, validation metrics and 2025 holdout remain frozen. Future fits must use a new experiment/version ID and explicit training snapshot; never append 2026 rows to old model inputs in place.
