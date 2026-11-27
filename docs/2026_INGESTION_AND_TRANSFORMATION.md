# Phase 11B ingestion and transformation

Captured on November 27, 2026 (America/New_York). Sources are the [official TLC listing](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) and [MTA dataset 5wq4-mkjj](https://data.ny.gov/d/5wq4-mkjj). The immutable raw object/response paths, exact SoQL query URLs, UTC retrieval times, HTTP metadata, checksums, schema fingerprints, observed ranges and statuses are in `data/raw/2026/tlc_manifest.json` and `data/raw/2026/mta_manifest.json`. A capture time is not an original publisher release date.

## TLC source inventory

| Month | Bytes | Rows | SHA-256 |
|---|---|---|---|
| 2026-01 | 64,165,080 | 3,724,889 | `8b3933fe6f0d7b6d8826613c0dd724edc680ff7c49e2bd4c7635c05102728637` |
| 2026-02 | 58,683,353 | 3,399,866 | `5352ca800f29c40a221ed5b0c6392c451fde7fcd236a73651bd5aea74713a26c` |
| 2026-03 | 67,891,249 | 3,952,451 | `d7af794a7ac06cbbb5afb4d1df9e86d84f2e878584de708ff2ffca4bd7d234d9` |
| 2026-04 | 64,818,115 | 3,831,240 | `e03b82d5722a6b21d4fbce011afd8837495202c0b5db77ff0d8d15dd80834ba8` |
| 2026-05 | 69,699,174 | 4,090,836 | `9aa5a1609e2bf07d9051b7d530de05b1019e12a560ecb2c59c137c8b3a8b6750` |
| 2026-06 | 65,465,637 | 3,837,248 | `f340c62a18885c56176433c9db28e97d0a8a14e6e49869276ad8afb20ebf088b` |
| 2026-07 | 61,685,033 | 3,530,109 | `3260bb629c2f334055f8a566cbb02c15476b15120c45d7ad0aae46fc4bb06612` |
| 2026-08 | 59,043,961 | 3,336,716 | `6683a025443afcbb28ac4f238fcbb6334767dc69fab4a16b1eb16a78dcd013cd` |
| 2026-09 | 67,374,896 | 3,876,044 | `32d8d883e3fb9c0d681f4d47b205afe0fcb2a4830739673b4dd3bafbac9b0086` |

The nine 2026 files contain **33,579,399** rows and **578,826,498** bytes. December 2025 is reused from the verified historical raw file with SHA-256 `eaba7ff61ebb6453fc6f673fda43d621380307f869b768b124992e8486c785e1`; it is not recopied or modified. The 2026 snapshot ID `v2026-dffc2fda84a06e53175e` includes captured source hashes and retrieval metadata. The builder validates all raw checksums before each run.

`src/phase11b_sources.py` downloads only January–September, resumes partial transfers, validates size/footer/schema, and stores each completed byte stream beneath its content hash. MTA extraction re-queries the observed maximum, uses a bounded station/month filter and 50,000-row pages, verifies count reconciliation, and preserves raw response bytes. Its snapshot ID is `v2026-3de36cc1393addb953af`. The selected station API returned **230,216** source rows through **2026-11-19**. The source clock, not the dataset modification clock, determines the cutoff.

The separately captured MTA dataset metadata and max-timestamp response are recorded under `mta_metadata` in the MTA manifest, including publisher `rowsUpdatedAt=1795621151` and `viewLastModified=1795620337`. Those clocks describe dataset updates, not first publication of a station-day observation.

| Month | API rows | Pages | Observed timestamp range |
|---|---|---|---|
| 2026-01 | 25,995 | 1 | 2026-01-01T00:00:00.000 to 2026-01-31T23:00:00.000 |
| 2026-02 | 22,549 | 1 | 2026-02-01T00:00:00.000 to 2026-02-28T23:00:00.000 |
| 2026-03 | 24,390 | 1 | 2026-03-01T00:00:00.000 to 2026-03-31T23:00:00.000 |
| 2026-04 | 22,531 | 1 | 2026-04-01T00:00:00.000 to 2026-04-30T23:00:00.000 |
| 2026-05 | 22,618 | 1 | 2026-05-01T00:00:00.000 to 2026-05-31T23:00:00.000 |
| 2026-06 | 21,333 | 1 | 2026-06-01T00:00:00.000 to 2026-06-30T23:00:00.000 |
| 2026-07 | 21,986 | 1 | 2026-07-01T00:00:00.000 to 2026-07-31T23:00:00.000 |
| 2026-08 | 21,680 | 1 | 2026-08-01T00:00:00.000 to 2026-08-31T23:00:00.000 |
| 2026-09 | 18,644 | 1 | 2026-09-01T00:00:00.000 to 2026-09-30T23:00:00.000 |
| 2026-10 | 17,603 | 1 | 2026-10-01T00:00:00.000 to 2026-10-31T23:00:00.000 |
| 2026-11 | 10,887 | 1 | 2026-11-01T00:00:00.000 to 2026-11-19T23:00:00.000 |

The taxi builder applies the frozen historical filter: pickup in named partition, drop-off at or after pickup, duration at most 24 naive wall-clock hours, and directional location ID 132 or 138. No `request_source` filter, duplicate deletion, or winsorization is applied. Taxi dates are source local civil dates without UTC conversion. Station targets sum `ridership` once per source category row; `transfers` is audited separately and never added. Daily outputs and partition contribution lineage are in `data/processed/v2026/`.

Rerun with `python src/phase11b_sources.py tlc`, `python src/phase11b_sources.py mta`, `python src/build_2026_targets.py all`, and `python src/validate_2026_targets.py`. Reacquisition of revised publisher bytes creates a new content-addressed raw version. The source manifests are the capture selection for derived outputs.
