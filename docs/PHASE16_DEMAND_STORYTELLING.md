# Phase 16 demand storytelling

## Viewer journey

The start screen remains the frozen 2026 historical simulation. It now leads with a single-series daily observed-versus-predicted chart, a synchronized signed-error chart, and an observed holiday explorer. Model reliability, benchmarks, monthly error, horizon accuracy, and coverage remain below these charts. The other contexts and expert views remain available.

Before Phase 16, the first charts compared WAPE by year, series, and protocol. A general viewer had to infer actual demand from error percentages. The historical demand view also omitted station values because it recognized `complete` but not the validated `complete_daily_aggregate` status. The 2025 forecast chart skipped missing dates before plotting, which could connect lines over gaps. The 2026 horizon control looked global although it only selected a horizon detail. These issues drove the chart order, coverage fix, explicit calendar axes, and renamed control.

The 2026 daily series selector offers JFK and LaGuardia pickups and drop-offs and four named station complexes. The default is JFK pickups in July 2026. The frozen July observations show a rise after July 4; the default is a verified period with 31 scored horizon-7 dates, not a simulated holiday forecast. The user can switch protocol, family, forecast day, series, and month. The summary cards and advanced metrics retain their explicitly labeled horizon-7 populations. The “Inspect forecast day” control changes the daily charts and the horizon detail; it does not recalculate the benchmark or horizon-7 summary cards.

## Data sources

`python src/export_phase16_demand.py` builds the versioned assets in `dashboards/app/public/data/`.

| Chart | Source | Export | Rows |
| --- | --- | --- | ---: |
| 2026 observed versus predicted and signed error | Frozen selected Track A records in `data/forecasts/evaluation_2026/v1/historical_simulation_predictions.parquet` | `phase16_2026_h1.json` through `phase16_2026_h7.json` | 35,840 total; 5,072 at horizon 7 |
| Observed Thanksgiving, Christmas, and New Year windows | Validated `historical.json`, itself derived from the project's historical target export | `phase16_holidays.json` | 1,440 calendar rows |
| Existing 2026 evaluation comparisons | Frozen Phase 13 summary and matched benchmark files | `simulation_2026.json` | Existing contract |
| Existing 2025 expert views | Frozen 2025 dashboard exports | Existing `forecasts.json`, `holidays.json`, and related assets | Existing contract |

Each horizon file contains the exact selected policy row per protocol, series, issue date, horizon and target date. The chart plots predictions only for `eval_status=scored`. Actual observations require `label_eligible=true`. Missing dates and ineligible observations remain null gaps. Airport target months end September 2026; station coverage ends November 19, 2026. No unavailable Thanksgiving or December 2026 outcome is shown. No 2026 prediction interval or prospective issuance record is exported.

The holiday explorer contains one series at a time. It uses complete historical observations for 2022–2025. Every holiday has an explicit ±7-day calendar window. A year-to-year holiday-day bar appears only when the full window is complete. The 2022 New Year and 2025 Christmas windows are incomplete at the source-period boundaries. Individual observed dates still appear with an incomplete-window label. The index is absent where its eight reference weekdays are unavailable.

## Interpretation

Airport values are recorded yellow-taxi trips, and station values are estimated entries. They are never added or averaged together. The line chart, error chart, and table share the same selected scored population. WAPE is the sum of absolute errors divided by the sum of actual demand. Its denominator is evaluated separately for each target family or series. Positive signed error means the model predicted above actual demand.

The charts describe retrospective, source-timing-dependent evaluation. They do not demonstrate genuine 2026 issue-time performance, causal holiday effects, passenger counts, subway crowding, or future capacity needs.

## Regeneration

```powershell
python src/export_phase16_demand.py
python -m pytest -q tests/test_phase16_demand_export.py
```

The exporter checks frozen SHA-256 values before writing. The outputs carry the source hashes and method identifiers. It writes only public reporting assets.
