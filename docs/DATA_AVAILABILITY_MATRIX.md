# Data availability matrix

Phase 2 check: 2026-11-25. “Complete” means date/file presence under the stated extraction rule, not a census of every trip or station entry. See [TLC audit](TLC_SCHEMA_AUDIT.md), [MTA continuity](MTA_STATION_CONTINUITY.md), [holiday coverage](HOLIDAY_COVERAGE.md), and the [source manifest](../data/source_manifest.json).

| Source | Phase 2 acquisition | Period/date coverage verified | Grain | Forecast use |
|---|---|---|---|---|
| [TLC yellow taxi](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) | 48/48 official monthly Parquet files; 167,858,646 rows; 2,773,818,293 bytes | January 2022–December 2025; four daily airport series; 1,461 calendar days | Trip, then airport/date/direction | Primary label; publication lag applies |
| [TLC green/HVFHV](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) | None in Phase 2 | Links listed, rows unverified | Trip | Defer until justified |
| [MTA hourly 2020–2024](https://data.ny.gov/d/wujg-7c2s) | Server-side station-day API extracts for 2022–2024 | Four IDs × every day; 2024-12-31 sampled raw/aggregate match | Hour × complex × mode × fare, then station-day | Secondary target; publication lag applies |
| [MTA hourly 2025+](https://data.ny.gov/d/5wq4-mkjj) | Server-side station-day API extracts for 2025 | Four IDs × every day; 2025-01-01 sampled raw/aggregate match | Same | Secondary target |
| [PANYNJ ATD](https://www.panynj.gov/airports/en/statistics-general-info.html) | Official page/guide only; CSV URL and rows unverified | Publisher states 2000–present, monthly; exact latest row unknown | Month × airport × measure | Context or released lag only |
| [BTS domestic on-time](https://www.transtats.bts.gov/ot_delay/) | One 2024-11 ZIP: 575,404 national rows, 28,149,354 bytes | JFK/LGA domestic flight rows found; full history not downloaded | Reported flight | Historical actuals only |
| [NOAA daily summaries](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily) | Three stations, Dec 23–26 of 2022 and 2025: 24 station-days | Sample dates/fields verified; full 2022–2025 completeness unverified | Station-day | Observed weather after date; archived forecasts need separate validation |
| [OPM holidays / NYC events](https://www.opm.gov/policy-data-oversight/pay-leave/pay-administration/fact-sheets/holidays-work-schedules-and-pay) | Holiday rules and 16 target calendar windows generated | Event-specific dates/announcement vintages unverified | Date/event | Fixed holidays known ahead; event features require sourcing |

**Holiday windows:** TLC and selected MTA station-day date coverage are complete for Thanksgiving, Christmas, New Year, and November 15–January 7 in seasons 2022–23 through 2024–25. Thanksgiving and Christmas 2025 are covered; the 2025–26 New Year transition and study window are partial because January 2026 is outside extraction. The first day of 2022 has partial TLC drop-off coverage because December 2021 was not downloaded.

**Local processing:** the 2.58 GiB TLC raw collection was scanned file by file with DuckDB and not loaded wholesale into pandas. MTA queries return only four selected station complexes, 5,844 station-day rows total. Complete BTS histories and all-service TLC would substantially raise data volume and are outside Phase 2.
