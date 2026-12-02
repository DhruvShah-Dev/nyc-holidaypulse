# Phase 16 visual metric contract

| Visual | Population and rule | Units or denominator |
| --- | --- | --- |
| 2026 observed line | One selected series; label-eligible actuals only; explicit daily calendar axis | Recorded yellow-taxi trips or estimated station entries |
| 2026 predicted line | Same series, protocol and horizon; `eval_status=scored`; unavailable values are null | Same unit as selected series; dashed line |
| Absolute error and MAE | Scored dates where both actual and predicted exist; `abs(prediction − actual)`; MAE divides by scored count | Selected series unit |
| Signed error | `prediction − actual` on exactly the same scored dates | Selected series unit; positive is overprediction |
| WAPE | `100 × sum(abs(prediction − actual)) / sum(actual)` for the selected scored rows | Percent; never averages daily percentage errors |
| Holiday observed line | One series, holiday, year, and relative day; only source-complete observations | Selected series unit |
| Holiday observed index | `100 × actual / median(reference)` | Reference: eight complete same-weekday days 2–9 weeks before that year's holiday; null if fewer than eight |
| Holiday year comparison | Day-zero observed value only for a complete ±7-day window | Selected series unit; one bar per eligible year |
| Existing planning index | Existing forecast-derived `100 × forecast / issue-time comparable-day median` | Retained in 2025 Holiday Planner; each eligible record contributes once to its holiday and relative day |

Each 2026 horizon file contains all selected rows, including excluded rows for transparent gaps. Scored observations and predictions are joined by exact protocol, series ID, forecast origin, horizon, and target date. The exporter asserts uniqueness. The chart never connects across unavailable calendar dates and never creates values by interpolation. The row-level table gives the exact values behind the line and error charts to keyboard users.

For historical multi-series views, only common dates with every selected series contribute to the displayed mean per series. Missing common dates remain gaps. Airport taxi trips and subway entries never share a numeric volume axis. The 2025 planning chart averages **indices**, not volumes, and reports included years, contribution counts, and the record-level denominator rule. Incomplete windows contribute available individual dates to that planning diagnostic, but never to the observed complete-window year comparison.

The 2026 summary cards and most technical comparisons remain horizon 7 by contract. “Inspect forecast day” changes the new daily charts and highlighted horizon detail. Protocol and family selections affect the summary and charts. The selected series and target month affect the new daily charts only. The holiday selector and year affect the observed historical explorer only. This scope is visible next to each control and chart.
