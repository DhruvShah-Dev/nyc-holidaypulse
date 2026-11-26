# Forecast publication readiness

**Current status: historical reporting is ready for retrospective analysis; an operational seven-day publication is not validated.** The reporting files contain no future-dated forecast. Protocol A is a hypothetical complete prior-day feed. Protocol B is a simulated public-data feed. Neither reconstructs the exact historical files that were accessible at each issue time.

| Area | Current evidence | Gap before operational publication |
|---|---|---|
| TLC labels and recent features | Month-end +150 days is a conservative modeling assumption; current files can have revisions. | Log first-seen dates, file vintages and revisions; test with actual as-of snapshots. |
| MTA labels and recent features | D+28 is a separate scenario assumption; hourly-to-daily entry method has known caveats. | Verify release cadence, revisions and station mapping by vintage. |
| Model artifact freshness | Phase 6 champions were fitted at 2025-01-01 for 2025 backtests. | Define scheduled refits and issue-time artifact availability; early January historical rows expose a fit-after-issue defect. |
| Calibration freshness | Corrected v2 excludes 147 future-fit 2024 residual rows per calibration phase; its January 2025 policy is fixed. | Gather independent post-selection residuals and update without using future labels. |
| Independent validation | 2024 selected models and supplied calibration residuals overlap; 2025 was inspected retrospectively. | Prospectively validate a locked system on unseen periods and holiday events. |
| Drift and seasonal changes | Station historical tiers and Phase 7 thresholds are frequent in 2025; holiday coverage varies. | Monitor drift, recalibrate references, and evaluate more holiday seasons. |
| Weather and flights | No observed future weather or completed flight outcomes are used. | Obtain archived issue-time weather forecasts and flight schedules before adding them. |

A genuine seven-day product would also need a repeatable as-of ingestion snapshot, source freshness checks, failure behavior for missing inputs, prediction/interval artifact versioning, and monitoring after publication. Historical observed labels may differ from what was known at issue because source vintages were not retained. No live forecast should be published from Phase 8 exports.
