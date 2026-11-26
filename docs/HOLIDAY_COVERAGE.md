# Historical holiday target coverage

Calendar rules follow [US OPM's Thanksgiving definition](https://www.opm.gov/policy-data-oversight/pay-leave/pay-administration/fact-sheets/holidays-work-schedules-and-pay) and fixed Christmas/New Year's dates. For reproducibility, Thanksgiving window is Wednesday–Friday, Christmas is December 23–26, New Year is December 30–January 2, and full seasonal study is November 15–January 7. Exact dates and machine classifications are in [`holiday_coverage.json`](../data/validation/holiday_coverage.json).

| Season | Thanksgiving | Christmas | New Year transition | Nov 15–Jan 7 |
|---|---|---|---|---|
| 2022–23 | complete 3/3 | complete 4/4 | complete 4/4 | complete 54/54 |
| 2023–24 | complete 3/3 | complete 4/4 | complete 4/4 | complete 54/54 |
| 2024–25 | complete 3/3 | complete 4/4 | complete 4/4 | complete 54/54 |
| 2025–26 | complete 3/3 | complete 4/4 | **partial 2/4** | **partial 47/54** |

The table applies to **date coverage** of the downloaded TLC yellow target and the four selected MTA station-day extracts. It does not prove every source record was reported or every hour was complete. January 2026 target observations were not acquired, so 2025–26 New Year and seasonal windows cannot be called complete. The January 1, 2022 TLC drop-off series has partial prior-month source coverage, outside these holiday windows.

NOAA was sampled only on December 23–26 in 2022 and 2025; BTS only for November 2024; PANYNJ CSV and a complete NYC event table were not acquired. Their full-window coverage remains **unverified**, not zero or unavailable by inference.
