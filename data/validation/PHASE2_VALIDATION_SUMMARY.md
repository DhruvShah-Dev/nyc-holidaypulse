# Phase 2 validation summary

Run date: 2026-11-25. Source evidence is in [`tlc_files.json`](tlc_files.json), [`source_validation.json`](source_validation.json), [`mta_queries.json`](mta_queries.json), [`mta_station_reference.json`](mta_station_reference.json), [`mta_aggregation_checks.json`](mta_aggregation_checks.json), [`predictor_samples.json`](predictor_samples.json), and [`holiday_coverage.json`](holiday_coverage.json).

## Executed checks

`python -m pytest -q` completed with **64 passed, 0 failed, 0 skipped** in the final run. This includes 48 separate TLC file integrity/Parquet core-schema checks, four pilot source-to-lineage reconciliations, and checks for zone IDs, target keys, calendar/date coverage, missing-versus-zero behavior, invalid timestamps, MTA continuity and two raw-to-server daily sums, manifest provenance, and forecast availability. The first run failed 48 tests because the test used a PyArrow attribute unavailable in the installed version; the test was corrected and the full suite rerun successfully. This was a test implementation error, not a source-file failure.

The downloader independently verified all 48 TLC file byte lengths, SHA-256 values and Parquet metadata. The MTA downloader checked all 48 saved API response hashes and produced 5,844 station-day rows. The one BTS ZIP sample and NOAA station-day samples were opened and parsed. No full BTS history or PANYNJ CSV was acquired.

## Measured quality exceptions

Across 167,858,646 TLC rows: 19,898 pickup-after-drop-off timestamps; 1,140 trips longer than 24 hours; 2,828 pickups outside their named monthly file, including 407 airport-related rows; no null timestamps or null/out-of-range zone IDs in the scanned columns. The preliminary target rule excludes reversed, >24-hour and out-of-partition rows. Pilot duplicate core-tuple candidates were zero in four files; duplicate risk for all months remains unresolved because no universal trip ID exists.

The primary target table has 5,844 airport/date/direction keys: 5,842 complete monthly-file coverage and two partial January 1, 2022 drop-off keys. The secondary MTA extract has 5,844 station/day keys, no missing dates for the four selected IDs, and no duplicate keys. A complete day does not guarantee every underlying trip, fare row or hour is accurate.

## Unresolved limitations

1. Historical TLC **first-publication dates and file vintages** could not be recovered. Current HTTP `Last-Modified` values are not original release timestamps. The 150-day availability lag is an explicit conservative simulation assumption, not proof.
2. TLC Parquet timestamps have no timezone metadata; the inspected official dictionary does not specify timezone. Local wall-clock interpretation is flagged and should be confirmed before hourly analysis.
3. Source completeness and exact duplicate-trip counts cannot be proven solely from monthly files; Phase 3 should stress-test exclusion rules and late/cross-month records.
4. MTA names and coordinates changed for some stable complex IDs; full hourly/fare-key continuity and methodology comparability are not proven by daily presence and two boundary-day reconciliations.
5. January 2026 target data, PANYNJ CSV, full NOAA daily history, complete BTS flight history, archived weather forecasts and pre-issue flight schedule vintages were outside this extraction. The 2025–26 New Year target window is partial.

## Phase boundary

No exploratory analysis, feature engineering, model training, forecast scores, or dashboard was produced. The next phase can clean and model the acquired daily tables after the documented source decisions are accepted.
