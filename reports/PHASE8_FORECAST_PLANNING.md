# Phase 8: historical forecast exports and holiday demand planning

## Scope and calibration correction

The historical reporting layer contains 11,688 daily actual rows, 50,848 selected-champion forecast rows (10,304 October–December 2024 diagnostic and 40,544 2025 test), matching uncertainty and planning facts, 19,376 forecast holiday-window rows, and 3,040 holiday historical-actual rows. Eight series and two simulated availability protocols remain separate. Point forecasts and champion choices are unchanged. No future forecast or dashboard was produced.

The Phase 7 source-release check correctly excluded 5,040 Protocol B unavailable 2024 candidate residual rows under the stated assumptions. The latest eligible B TLC target was **2024-07-31** (assumed release 2024-12-28); August 1 onward was ineligible at the January 1 freeze. The Phase 8 observation-level audit also found **147 2024 station forecast residual rows per calibration phase** (63 A, 84 B) with a model fit date of 2024-01-01 after their late-December 2023 issue dates. Forty-five per phase also have a training cutoff after issue. The original policy checked eventual label availability but missed prediction availability. The same pattern occurs in **147 frozen 2025 point rows** issued in late December 2024 before the 2025-01-01 model fit; these remain explicit retrospective artifacts with `point_issue_feasible=false` and null intervals.

The original Phase 7 directory is untouched. `data/forecasts/reliability_availability_v2/` holds corrected intervals, alerts, metrics, policy and row-level deltas. The fixed U1→U0→U2 rule and quantile convention were preserved. Diagnostic calibration falls from 13,552 to **13,405** rows; locked 2025 calibration falls from 35,952 to **35,805**. **11,360** interval rows have a changed bound and **51** alert rows change. No 2025 outcome selected the correction or calibration method.

For 2025 all-horizon 90% intervals, A airport coverage/mean width remain **91.49% / 1,385.5 trips**; A station changes from **91.76% / 23,960.7 entries** to **91.63% / 23,691.7**. B airport remains **88.79% / 1,140.5 trips**; B station coverage remains **88.92%**, while width changes from **20,181.5** to **20,170.8 entries**. Available 2025 intervals remain **40,208 / 40,544**; the 336 early-issue bounds remain null. These are retrospective, descriptive uncertainty intervals without a coverage guarantee.

## 2025 one-date planning view

Business summaries fix **horizon 7**, producing one forecast per series and target date. WAPE is recalculated from these rows and differs slightly from the Phase 6 all-horizon score:

| Protocol | Family | Horizon-7 WAPE | 90% coverage |
|---|---|---:|---:|
| A, hypothetical prior-day feed | Airport yellow taxi | 10.10% | 91.36% |
| A, hypothetical prior-day feed | Subway station | 6.74% | 91.36% |
| B, assumed public-data lag | Airport yellow taxi | 8.67% | 88.93% |
| B, assumed public-data lag | Subway station | 6.47% | 88.86% |

Every family/protocol cell has 1,460 horizon-7 forecast rows and 1,436 available interval rows. Full horizon and series metrics are separate exports. WAPE is summed absolute error divided by summed actuals within one demand unit family. Taxi trips and estimated station entries are never combined.

## Planning findings and holiday examples

The index compares the forecast to an issue-eligible comparable weekday median. Tiers use the forecast's historical-reference percentile. The optional review flag requires an elevated tier and 90% width at least 25% of the point, with a feasible point and available interval. It is a manual-review cue, not a capacity exceedance alert. Horizon-7 eligible review rates are A airport 26.6%, A station 45.2%, B airport 21.8%, B station 33.3%. Station tiers are frequently elevated, so tiers are the primary display and review is secondary. Exact frequencies and retrospective precision/recall are exported.

`historical_forecast_examples.csv` contains issue/target/horizon/model/point/actual/error/bounds/index records across both demand families and Thanksgiving, Christmas and New Year's 2025. It deliberately includes each group's largest miss and a median-ranked example. A Rockefeller forecast for **2025-12-04** was **24,924** estimated entries versus **66,770** observed (error −41,846); its corrected 90% interval was **16,764–33,084**. Thanksgiving ±7 in 2025 is a complete test window. Christmas and New Year's ±7 windows cross the test boundary, so their anchor dates may be shown individually but their full windows are not scored as complete 2025 events. The 2025–26 New Year and November 15–January 7 season are incomplete in the acquired target range.

## Publication readiness and dashboard handoff

The exports support retrospective charts with explicit protocol and status labels. They do **not** establish an operational forecast. TLC first-publication vintages and revisions, MTA release timing, source freshness, independent post-selection calibration, current model artifacts, drift monitoring, and issue-time weather/flight inputs remain unresolved. A Phase 9 dashboard should separate airport and station units, include a protocol selector, default to horizon 7 for one-date views, show actual/point/bounds together, expose null interval status, and filter holiday summaries to complete windows. Every forecast should be labeled historical backtest. Phase 9 requires separate instruction.

Validation: 62 reporting checks and 5 focused Phase 8 tests passed. The full repository suite passed 89 tests earlier in this phase. A repeated build produced identical hashes for all 26 generated reporting, corrected interval and audit files; see [Phase 8 validation](../data/validation/PHASE8_VALIDATION_SUMMARY.md).
