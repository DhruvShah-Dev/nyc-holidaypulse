# Data and asset attribution

The root [MIT license](../LICENSE) applies to original NYC HolidayPulse code and accompanying project documentation. It does not relicense source datasets, third-party dependencies, agency names or marks.

| Source | Use in this project | Publisher terms |
|---|---|---|
| [NYC TLC yellow taxi trip records](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) | Daily aggregate counts for four JFK/LaGuardia pickup and drop-off flows, 2022–2025 | TLC's published trip-record page and applicable [NYC Open Data terms](https://opendata.cityofnewyork.us/overview/). Raw monthly Parquet is excluded from Git. |
| [MTA hourly ridership, 2020–2024](https://data.ny.gov/d/wujg-7c2s) and [2025 onward](https://data.ny.gov/d/5wq4-mkjj) | Daily aggregate entries for four station complexes, 2022–2025 | [OPEN-NY Terms of Use](https://data.ny.gov/dataset/OPEN-NY-Terms-Of-Use/77gx-ii52), including any dataset-specific terms. |

The browser JSON under `dashboards/app/public/data/` contains historical aggregates, model outputs and planning indicators, not raw trip or hourly ridership records. The figures under `reports/` are generated from those aggregates. Original data may be revised by its publishers; the project records source retrieval and checksums in [the source manifest](../data/source_manifest.json). Agency attribution is for provenance and does not imply endorsement.
