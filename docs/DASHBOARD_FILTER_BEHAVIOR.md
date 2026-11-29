# Dashboard filters

Defaults: Protocol B, horizon 7, 2025 test, both families, all holiday dates, issue-feasible points only, intervals visible. Reset restores those defaults. Protocol A is the hypothetical timely-feed scenario; B uses simulated source release delays. Horizon 1 is issue-date target, horizon 7 is issue date plus six days. Target dates and issue dates are labeled separately.

Period, holiday, date range and issue-feasibility filters apply to all page views. Family, airport, direction and station selectors narrow their relevant series. Airport and station pages further constrain their own family. The holiday filter uses membership in the separate holiday-window table; the same forecast cannot be counted twice in KPI calculations. The date range acts on target date. Empty selections show a message, not a zero. Intervals toggles chart bounds only, while interval KPI denominators remain available-bound records.

The audit toggle includes the 147 issue-infeasible 2025 point rows and marks the view. This changes selected-model WAPE for Protocol A station and Protocol B station at horizon 7; corrected interval coverage stays the same because those rows have null bounds. The holiday planner shows available individual dates for incomplete Christmas and New Year windows; it does not infer full-season completeness.

## Phase 15B clarification

In the 2026 Historical Simulation view, the Horizon detail selector highlights a day in the horizon diagnostic. The selected-versus-benchmark table remains an exact matched-key comparison over all horizons 1–7 and the full eligible period; changing Horizon detail does not change that table. Reset returns Protocol A, airport taxi trips, and day 7. Missing reporting groups display an unavailable state rather than a zero metric.
