# Forecast information availability

## Four distinct clocks for TLC

1. **Trip occurrence:** local wall-clock pickup/drop-off in a row.
2. **Source month:** the `yellow_tripdata_YYYY-MM.parquet` filename; most rows' pickup times fall inside that month, but 2,828 do not across the 48 files.
3. **File publication/revision:** the current HTTP `Last-Modified` and ETag are recorded in `tlc_files.json`; `Last-Modified` can reflect a revision or object migration, not the original publication date.
4. **Analyst availability:** the earliest time a historical analyst could actually retrieve a particular file vintage. This was **not reconstructed** for 2022–2025.

[TLC says](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) monthly trip files are typically published with about a two-month delay to allow submissions. This is a typical lag, **not** an exact as-of timestamp for each file. Current HEAD metadata for the four pilot files give last-modified dates of 2022-06-30 (Feb 2022), 2024-02-22 (Dec 2023), 2025-01-17 (Nov 2024), and 2026-03-25 (Dec 2025). These do not prove when first published. Historical revision snapshots were not found in the official trip page.

For experimental evaluation only, define a **conservative assumed availability date** of source month end + **150 calendar days**. This is a declared modeling assumption, not historical evidence or a guarantee. Use a file only if its assumed availability date is no later than forecast issue date. An even stronger retrospective claim requires an archived file-vintage/release log. Future runs can record actual first-seen dates going forward.

## Two protocols

**Phase 4 implementation note:** [`FORECAST_ORIGIN_PROTOCOL.md`](FORECAST_ORIGIN_PROTOCOL.md) fixes a beginning-of-day midnight New York convention: horizon 1 targets issue date T and horizon 7 targets T+6. The protocol descriptions below were Phase 2 planning examples. Phase 4 also adds a separately assumed 28-day MTA delay for its publication-aware simulation; actual MTA historical release vintages remain unverified.

**A — Historical demand forecasting:** fixed chronological train 2022–2023, validation 2024, test 2025. Seven-day predictions use calendar variables known at the origin and any older source records meeting the 150-day availability rule. This evaluates historical predictive skill on the currently available, revised labels; it is **not** a real-time historical reconstruction of file vintages. No same-day observed weather or flight outcomes enter predictors.

**B — Publication-aware operational forecasting:** at issue date T, include only monthly TLC files with logged actual first-seen dates (prospective) or the 150-day assumed lag (historical simulation). Forecast the next seven local dates T+1 through T+7 from calendar and other genuinely available sources. Yesterday's TLC target is unavailable under this protocol. A seven-day horizon is technically possible, but the most recent public label may be roughly five months old under the conservative assumption; operational accuracy and value are untested. A timely private operational feed would be a different product and must be labeled separately.

## Other inputs

| Source | Historically observed | Known before seven-day forecast? | Evidence/limit |
|---|---|---|---|
| MTA hourly entries | Weekly published aggregates | Only older released observations | [MTA datasets](https://data.ny.gov/d/5wq4-mkjj); historical weekly vintages not captured |
| BTS domestic flights | Completed flights, cancellations, delays; monthly reporting | No for travel dates ahead | [BTS on-time portal](https://www.transtats.bts.gov/ot_delay/) and 2024-11 sample; scheduled columns inside later published records do not prove prior availability |
| PANYNJ ATD | Monthly passenger/flight/ground totals, revised | Only previously published months | [ATD guide](https://www.panynj.gov/content/dam/airports/statistics/statistics-general-info/airport-traffic-dashboard-user-guide.pdf); CSV retrieval and vintages unverified |
| NOAA daily observations | JFK, LGA, Central Park temperatures, rain, snow, wind | No for future dates | [NCEI API](https://www.ncei.noaa.gov/access/services/data/v1); 2022/2025 Christmas samples validated |
| Fixed holidays | Computable dates | Yes | [OPM rules](https://www.opm.gov/policy-data-oversight/pay-leave/pay-administration/fact-sheets/holidays-work-schedules-and-pay) |
| Specific NYC events | Organizer-specific schedules | Only if preannounced by issue time | Historical announcement archive not built |

[NOAA's NDFD archive](https://www.ncei.noaa.gov/products/weather-climate-models/national-digital-forecast-database) is a plausible future weather-forecast source from 2020 onward, but no issue-time GRIB sample or point extraction was performed in Phase 2. [PANYNJ's guide](https://www.panynj.gov/content/dam/airports/statistics/statistics-general-info/airport-traffic-dashboard-user-guide.pdf) mentions schedule data since 2015, but does not establish an archived schedule vintage available before each flight date. Both remain optional research tasks; neither is a validated Phase 2 feature.
