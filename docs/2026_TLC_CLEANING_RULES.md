# 2026 TLC cleaning review

The current builder is [`build_airport_targets.py`](../src/build_airport_targets.py). It scans each named source month, accepts pickup inside that month, `dropoff >= pickup`, duration ≤24 elapsed hours, then emits separate pickup/drop-off counts for zones 132 and 138. It has no row-level rejection table. The 2022–2025 outputs and their rules are frozen for this phase.

| ID | Input | Current behavior | Rationale and risk | False exclusions / impact measure | Recommended treatment and regression test |
|---|---|---|---|---|---|
| T01 | Pickup/drop-off time | Reversed times excluded | Chronology; vendor clock errors could remove real trips | Count by month, airport, holiday, hour; test equality and one-second reversal | Flag `reversed_time`; quarantine, do not silently repair |
| T02 | Both times | >24 hours excluded | Implausible duration; elapsed-time interpretation of naive wall clocks is uncertain at DST | Count 24h boundary, spring/fall weekends; test 24h exactly, 24h+1µs, DST | Flag `long_duration`; retain raw and sensitivity aggregate |
| T03 | Pickup time, filename month | Out-of-month pickup excluded | Avoid double counting and source contamination; can lose legitimate boundary trips | Measure ±2 days around month change and matching adjacent files; test Dec/Jan | Flag `pickup_outside_partition`; quarantine pending cross-partition dedup; no silent reassignment |
| T04 | Drop-off time, filename | Cross-month drop-off retained | Correct directional service date; next-month day requires previous-month source | Compare boundary day counts by source month; test Sep→Oct and Dec→Jan | Keep with partition lineage; only label complete when required adjacent partitions exist |
| T05 | PULocationID/DOLocationID | Null or other zone does not enter that direction | Airport classification uses zone 132/138; invalid opposite endpoint can still count | Count null/out-of-range per endpoint and target effect; test one valid/one null | Flag each endpoint independently; require valid matching endpoint for its directional count |
| T06 | Core tuple, optional fields | No global dedup (four pilot months had zero candidates) | No universal trip ID; exact tuples may be legitimate repeated trips | Candidate rates by file and cross-file boundary; test duplicate and collision | Flag candidates, never auto-delete without identity evidence; publish sensitivity |
| T07 | Both zone IDs | Same-airport trips retained, each direction once | Could be short legitimate trips; can inflate two different directional series if summed | Count by airport/day and holiday; test same-zone row contributes once to each series | Retain with `same_airport` flag; never sum directions as unique trips |
| T08 | Naive timestamps | Local New York wall date, no conversion | Dictionary omits timezone; UTC conversion would shift days | Midnight and DST sensitivity by direction; test 23/25-hour dates | Preserve raw timestamp, document assumption, derive civil date without UTC conversion |
| T09 | Object/file version | Existing checksum only at download | Later source revisions could change labels and estimates | Compare ETag/SHA-256, counts and daily deltas across snapshots; test changed hash | Immutable versioned raw object; never overwrite a vintage |
| T10 | Monthly partitions | Missing month marks partial/unavailable coverage | Missing files can yield false zeros, especially drop-offs on first day | Count missing required partitions/day/direction; test absent previous month | Null target and ineligible label until required partitions verified |

The historical audit measured 19,898 reversed rows, 1,140 >24h rows, and 2,828 pickup-outside-file rows across 167.9m 2022–2025 rows; 407 out-of-month rows were airport-related. These are overall counts and do **not** quantify holiday or midnight bias. The preliminary cutoff may materially alter narrow midnight/month-boundary holiday comparisons even when its all-year rate is small. Phase 11B must report affected directional day counts and relative differences for Thanksgiving, Christmas and New Year windows before deciding any 2026 treatment change.

## Proposed processing layers

1. Store immutable source bytes under a content-addressed raw vintage with URL, retrieval time, HTTP metadata and SHA-256.
2. Standardize the four target fields and optional extras using explicit casts; accept nullable additions such as 2026 `request_source` without changing target meaning.
3. Compute explicit row-quality flags and original/derived local dates; preserve rejected-row reason counts and sampled provenance, without copying sensitive full rows unnecessarily.
4. Define accepted target population in a versioned rule policy. Distinguish deterministic rejection from uncertain duplicate candidates.
5. Aggregate by `(service_date, series_id, source_snapshot_version)` with source-partition contribution lineage and required-partition coverage. Reconcile accepted + excluded counts to scanned rows, accounting for one row contributing to two directions.

This design does not alter the historical target population. Any 2026 change to acceptance needs a parallel sensitivity build and a new rule version, with a bridge comparison against the old rule on overlapping months.
