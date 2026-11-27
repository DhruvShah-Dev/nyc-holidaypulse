# 2026 source audit (Phase 11A)

Verified 2026-11-27 18:27:15–18:27:39 UTC (13:27 ET). Evidence, response SHA-256 values and exact SoQL query URLs: [`phase11a_source_probe.json`](../data/validation/phase11a_source_probe.json), produced by [`audit_2026_sources.py`](../src/audit_2026_sources.py). This is a bounded metadata and recent-hour probe, not a full 2026 ingestion validation.

## Baseline and source boundaries

The working tree was clean before this audit; HEAD was `cbaed93` (`Publish NYC HolidayPulse portfolio release`). The existing 2022–2025 target artifacts are `data/processed/tlc_airport_daily.parquet` (5,844 directional day keys), `tlc_airport_daily_by_partition.parquet`, and `mta_station_daily.parquet` (5,844 station days). Frozen features and forecast artifacts are local and unmodified. Key baseline SHA-256 values are recorded in [Phase 11A validation](../data/validation/PHASE11A_VALIDATION_SUMMARY.md). The fixed source assumptions are TLC month-end +150 calendar days and MTA service date +28 days for simulated publication-aware features; these are not measured release times. See [`feature_availability_policy.json`](../config/feature_availability_policy.json).

## TLC yellow taxi

The [official TLC page](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) lists January–September 2026 yellow Parquet partitions, and no October or November partition in its 2026 section at verification. All nine linked object paths returned HTTP 200 and valid Parquet footers through bounded byte ranges. Their combined object size is **578,826,498 bytes (552.0 MiB)** and footer row count is **33,579,399**. No trip rows were downloaded or scanned.

| Month | Bytes | Footer rows | HTTP Last-Modified (UTC) |
|---|---:|---:|---|
| Jan | 64,165,080 | 3,724,889 | Mar 25 15:46 |
| Feb | 58,683,353 | 3,399,866 | Mar 25 15:46 |
| Mar | 67,891,249 | 3,952,451 | Apr 28 18:56 |
| Apr | 64,818,115 | 3,831,240 | Jun 5 20:44 |
| May | 69,699,174 | 4,090,836 | Jun 26 21:07 |
| Jun | 65,465,637 | 3,837,248 | Sep 17 18:34 |
| Jul | 61,685,033 | 3,530,109 | Sep 17 21:03 |
| Aug | 59,043,961 | 3,336,716 | Oct 1 13:38 |
| Sep | 67,374,896 | 3,876,044 | Oct 29 13:56 |

`Last-Modified` and ETag are object metadata, **not evidence of first publication**. TLC describes a typical two-month delay and warns of possible schema standardization; it does not give a per-file original-release log. The first date this project observed these object versions is the probe timestamp above. Historical analyst availability before that cannot be established from this probe.

All nine footer schemas retain `tpep_pickup_datetime`, `tpep_dropoff_datetime` as microsecond timestamps with `isAdjustedToUTC=false`, and both zone IDs as optional `int32`; these match December 2025. January–May have the same 20 physical fields as December 2025. June–September add optional string `request_source`, absent in the 2025 schema and [March 2025 yellow dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf). The dictionary still describes the four target fields and `cbd_congestion_fee`, but it does not document `request_source` or explicitly define the timestamp timezone. No row-level null, range, or new-field value checks were performed. A full row sample and quality profile are Phase 11B gates.

September 30 is the latest *potentially* fully covered taxi pickup date. September drop-offs can cross into October; October 1 drop-offs require the missing October partition. Actual accepted September target values and September 30 completeness are unverified until row-level ingestion. The 2025 scale suggests roughly 0.55 GiB input disk for these nine partitions, plus working space for immutable copies, scan spill, and versioned outputs; budget at least 2 GiB free before processing, monitor memory and DuckDB spill. Do not extrapolate row-group processing time from footer reads.

## MTA hourly subway ridership

The official [dataset](https://data.ny.gov/d/5wq4-mkjj) and [Socrata API](https://data.ny.gov/resource/5wq4-mkjj.json) were queried with `max(transit_timestamp)`, not inferred from page metadata. Dataset maximum is **2026-11-19 23:00 local**. All four selected complexes have that latest timestamp. For each complex on November 15–19, each service date has distinct 00:00–23:00 hour timestamps (24), with positive source-row counts. November 19 totals are 52,839 (225), 94,572 (607), 141,554 (610), and 164,352 (611) estimated entries. This establishes observed hourly timestamp coverage in the sampled days; it does not certify all fare/payment categories or publisher completeness. A bounded duplicate query found zero duplicate `(complex, timestamp, payment_method, fare_class_category, transit_mode)` groups since November 15; earlier 2026 remains unprofiled.

The four IDs remain present and map to one name/coordinate combination each in this recent window. ID 610's name and ID 611's name retain the 2025 ordering/description shown in the [continuity audit](MTA_STATION_CONTINUITY.md); a full-year versioned metadata comparison remains necessary. The live field names/types match the documented 2025 schema: timestamp, mode, complex ID/name, borough, payment method, fare class, ridership, transfers, coordinates and georeference. Numeric API measures are strings in JSON and require explicit conversion. The dataset's `rowsUpdatedAt` is **2026-11-25 15:39:11 UTC** and `viewLastModified` is **15:25:37 UTC**. Neither is an observation timestamp or a per-record first-publication time. The source has no row publication field in this schema.

**Thanksgiving, November 26, 2026:** no MTA observation exists because the dataset maximum is November 19. No TLC November partition is listed. Actual Thanksgiving target values for all eight series are unavailable from the audited public sources as of this snapshot. For a new issue on November 27, the latest *verified observed* MTA service date is November 19 and the latest TLC partition is September; neither implies issue-time availability on historical dates.

### Remaining source checks

Phase 11B must capture raw response bytes/checksum, query pagination and total counts; profile all 2026 station days including DST dates, zeros, duplicate categories, missing hours, metadata changes, and source revisions; then reconcile day sums with independent API aggregates. It must scan the acquired TLC rows for quality flags and compare the September boundary with October when available. Re-probe sources before each release; these findings are time-stamped snapshots.
