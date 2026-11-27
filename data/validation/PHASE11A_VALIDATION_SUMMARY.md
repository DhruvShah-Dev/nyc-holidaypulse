# Phase 11A validation summary

Audit run: 2026-11-27 18:27:15–18:27:39 UTC (13:27 ET). Official TLC and MTA source URLs, exact API queries, response SHA-256 values, HTTP metadata, Parquet footer schemas/row counts and sampled MTA station-day results are retained in [`phase11a_source_probe.json`](phase11a_source_probe.json). [`audit_2026_sources.py`](../../src/audit_2026_sources.py) downloaded only TLC Parquet metadata byte ranges and bounded MTA query results; it did not download any 2026 trip partition or train a model. TLC first-publication dates and MTA row-level first-publication dates remain unknown.

## Frozen local artifact baseline

SHA-256 values recorded before edits and rechecked by `tests/test_phase11a_contract.py`:

| Artifact | SHA-256 |
|---|---|
| `data/processed/tlc_airport_daily.parquet` | `d6aa17072d1b373673268bc6e4323e5ef9c166eb84d6dccb5176f7f70171bcc5` |
| `data/processed/tlc_airport_daily_by_partition.parquet` | `14773de5fc6dc7f04840c03b136f04fd6c72278c4715a66cd211b5a91573da73` |
| `data/processed/mta_station_daily.parquet` | `95eaa579ebf4d9b467154cad7343ec7a46a581f291bf2a5295ed65845acf902f` |
| `data/features/features_publication_aware.parquet` | `88a98d0040d08d7244ad55fcfb3aacd45e37cc1da6072773ff5f0e33f2c9b186` |
| `data/features/features_recent_data.parquet` | `5cbfbff84c77b75d383e04d9625c2360dc74ca22670d77f768172108fe5dcab6` |
| `data/forecasts/advanced/selected_comparison_predictions.parquet` | `fca9abca2d28e15b9902b8a939118b9bd61e1ac79ffc2018ba118ff754251591` |
| `data/forecasts/advanced/champion_model_policy.json` | `4a8db2dac3b5c7dbdb2fee32958a3989e1cfc6ce9d9ab1751bbfba29b08b3953` |
| `data/forecasts/reliability_availability_v2/calibration_policy_v2.json` | `dd0cebeeabe4918e1ba443b7bcdbc20d757cf3c2d15ee2df00bc6878300b15f4` |

## Checks and scope

The Phase 11A test checks baseline hashes; all nine linked TLC objects and required footer schema fields; the June `request_source` addition; holiday/calendar horizon dates; rejection of a post-issue fit; actual v2 future-fit flags; source update versus observation dates; no sampled MTA date beyond source max; historical target key uniqueness and units; and explicit TLC/MTA assumed release lags. The complete repository test suite was also run; see the recorded result below.

These checks validate audit logic and existing local invariants only. They **do not** validate complete 2026 ingestion, all 2026 TLC rows, every MTA category/hour, source first-publication times, publisher-certified station-day completeness, or a prospective forecast. September 30 TLC pickup coverage is potential, not an accepted target value. A source update timestamp is never treated as a service-day completion proof.

## Test results

- `python -m pytest -q tests/test_phase11a_contract.py`: **8 passed in 1.20s** after the final source probe.
- `python -m pytest -q`: **104 passed in 137.84s**, including the final eight Phase 11A tests and the existing repository suite.
- `git diff --check`: no whitespace errors (Git reported only an LF/CRLF working-copy warning for `PROJECT_PLAN.md`).

No complete 2026 ingestion validation was claimed or run.
