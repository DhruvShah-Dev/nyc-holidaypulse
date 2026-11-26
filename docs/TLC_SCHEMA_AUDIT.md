# TLC yellow-taxi schema and source audit

Checked 2026-11-25 against the [official TLC monthly Parquet files](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). Machine-readable evidence: [`tlc_files.json`](../data/validation/tlc_files.json), [`source_validation.json`](../data/validation/source_validation.json), and [`tlc_target_build.json`](../data/validation/tlc_target_build.json). Original files are preserved under `data/raw/tlc/yellow/`; each has a SHA-256 in the [manifest](../data/source_manifest.json).

## Download and scale

Pilot months: ordinary February 2022, December 2023, November 2024, December 2025. All four were accessible and readable, so all 48 January 2022–December 2025 partitions were fetched. There are no missing requested monthly files. Total: **167,858,646 rows; 2,773,818,293 bytes (2.58 GiB)**. By year:

| Year | Files | Rows | Bytes |
|---|---:|---:|---:|
| 2022 | 12 | 39,656,098 | 615,099,663 |
| 2023 | 12 | 38,310,226 | 635,743,618 |
| 2024 | 12 | 41,169,720 | 693,001,713 |
| 2025 | 12 | 48,722,602 | 829,973,299 |

The files were streamed to disk, checked for remote byte size, hashed, and opened with PyArrow. DuckDB scanned their columns for the metrics below. The downloader retries and resumes `.part` files; reruns verify existing SHA-256 and size before skipping.

## Actual schema

All 48 have `tpep_pickup_datetime` and `tpep_dropoff_datetime` as Parquet timestamps without timezone, and `PULocationID`/`DOLocationID` as integers. In January 2022–January 2023, location IDs and `VendorID` are BIGINT, while `passenger_count` and `RatecodeID` are DOUBLE. From February 2023, location IDs and `VendorID` are INTEGER, while `passenger_count` and `RatecodeID` are BIGINT. `airport_fee` changes case to `Airport_fee`. All 2025 files add `cbd_congestion_fee` DOUBLE, as [TLC documents](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). Core airport fields remained query-compatible across years. Exact per-month physical types are in `source_validation.json`.

The [TLC dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf) defines the pickup/drop-off times and zone IDs but does not establish a timezone in the inspected text. The Parquet type has no timezone metadata. This project interprets reported timestamps as **New York local wall-clock values**, without applying a UTC conversion, and marks that as an unresolved source convention. Phase 3 should retain this caveat and check any official technical clarification before hourly analysis.

## Quality measurements across 48 files

| Metric | Rows |
|---|---:|
| JFK pickup zone 132 (raw) | 7,960,129 |
| JFK drop-off zone 132 (raw) | 1,954,862 |
| LGA pickup zone 138 (raw) | 4,980,555 |
| LGA drop-off zone 138 (raw) | 1,967,301 |
| Both endpoints in an airport zone | 667,213 |
| Same airport zone at both endpoints | 498,719 |
| Null/out-of-range pickup or drop-off zone IDs | 0 |
| Null pickup or drop-off timestamps | 0 |
| Pickup later than drop-off | 19,898 |
| Drop-off more than 24 hours after pickup | 1,140 |
| Pickup timestamp outside named file month | 2,828 |
| Airport-related rows with pickup outside named month | 407 |

Raw zone counts include anomalous rows; they are **not** the accepted target counts. Pilot core-tuple duplicate candidates were zero in all four selected months, based on timestamp, zone IDs, distance, total, and vendor. This is not proof of zero duplicates across all files, and the source has no published universal trip ID. Same-zone airport records can represent actual short trips or source errors; they are retained if their timestamps pass rules and counted once in each separate directional series.

## Preliminary target rule and coverage

Only a row whose pickup timestamp falls inside its named source month, whose drop-off is not earlier than pickup and is at most 24 hours later, enters the target. Pickup and drop-off zone IDs independently select airport/direction. Drop-offs just after midnight can be attributed to the following service date, with their original source month preserved in `tlc_airport_daily_by_partition.parquet`. These rules are explicit **analytical validity decisions**, not TLC quality labels; they should be sensitivity-tested in Phase 3. Every airport date/direction has a row in `tlc_airport_daily.parquet`, with `coverage_status` and source partitions. The first day of 2022 has partial drop-off coverage because December 2021 was not acquired. There are 5,842 complete and 2 partial airport-date-direction rows; no fabricated zero-demand rows. Complete means required **monthly files were present**, not that every trip was reported.

Accepted totals in the 2022–2025 target table: JFK pickup **7,959,662**, JFK drop-off **1,954,695**, LGA pickup **4,980,368**, LGA drop-off **1,967,221**. Four directional series are separate counts. They do not measure unique airport visitors or air passengers.
