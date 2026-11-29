# Prospective calibration readiness

Intervals are unavailable in Phase 14A. The Phase 8 U1 residuals were generated under older model versions and lack the complete issue-time model, prediction, label-vintage and artifact chronology required for the new fit. The hypothetical Phase 13 January refit supplies no archived January model or source vintage. Reusing either interval width would silently change the calibrated model population.

A later calibration needs an independently held residual period, predictions feasible at each historical issue, captured labels available before calibration completion, a fixed quantile method and coverage target, and a separately timestamped and hashed calibration artifact. The preflight must reject future-dated or unknown residual dependencies. Point capability may pass with `interval_status=unavailable`; no interval should be emitted until this evidence exists.
