# Feature availability matrix

| Feature group | Protocol A issue-time rule | Protocol B issue-time rule | Included? | Risk/control |
|---|---|---|---|---|
| Civil calendar and fixed holidays | Deterministic ahead | Same | Yes | Exact dates; no target-derived holiday index |
| Series identity and target unit | Stable metadata | Same | Yes | No cross-unit target combination |
| TLC daily history | Complete D available at D+1, hypothetical | All required monthly files available after month end + 150 days | Yes | Filter per origin; partial keys excluded |
| MTA daily history | Complete D available at D+1, hypothetical | D available at D+28, separate unverified scenario | Yes | Configurable MTA policy; do not claim actual historical release |
| Target label | Historical value for offline assembly | Same | Carried, not a predictor | Current revision may differ from vintage known later |
| Phase 3 holiday demand indices | Computed on full historical data | Same | No | Evaluation-period leakage |
| Annual/global normalization or station ranks | Would require fitting | Same | No | Fit within a later training fold only |
| Airport/station contemporaneous cross-series actuals | Unverified | Unverified | No | Publication mismatch and target leakage |

The machine-readable [`external_feature_registry.csv`](../data/features/external_feature_registry.csv) covers NOAA observed weather, archived weather forecasts, BTS completed flights, scheduled flights, Port Authority monthly passenger counts, historical event schedules, and school calendars. All remain **deferred** because complete issue-time historical vintages or correct release semantics have not been validated. The small Phase 2 NOAA/BTS samples are insufficient for a full 2022–2025 modeling table. No external series was downloaded in Phase 4.
