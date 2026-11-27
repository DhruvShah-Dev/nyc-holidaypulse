# Leakage risk register

| Risk | Severity | Why it matters | Control |
|---|---|---|---|
| TLC publication lag (~2 months) | Critical | A seven-day public-data forecast cannot use yesterday's trip count at issue time. | Record file release dates; backtest with the same observed-label gap, or clearly label hypothetical operational-feed experiments. |
| BTS completed flights, delays, cancellations | High | Actual operations are known after travel and monthly publication. | Use only lagged published actuals; use archived schedules with issue time for future flight supply if obtained. |
| NOAA observed weather | High | Same-day actual temperature, rain, snow, wind are future facts at issue time. | Use archived weather forecasts or climatology; historical actuals only for explanatory analysis and already elapsed lags. |
| PANYNJ current/historical revisions | High | Monthly totals are not daily and historical numbers can change. | Snapshot CSV and release date; use prior published month only; no daily interpolation as observed activity. |
| MTA weekly publication/revisions | High | Recent station entries may be unavailable at issue time. | Capture weekly release lag, freeze vintage or conservatively lag features. |
| Event dates learned after occurrence | Medium | Post hoc event selection or cancellations can leak future knowledge. | Record announcement date/source; include only preannounced events at each issue time. |
| Threshold fitted on full history | Medium | Peak flag gets test-period information. | Fit thresholds on training fold only. |
| Timezone and DST | Medium | Hourly 01:00 repeats in autumn; local daily boundaries differ from UTC. | Use source local timestamp contract, preserve date, detect duplicate hour/keys before summing. |
| Cross-category counting | High | Adding overlapping categories or pickup+drop-off creates inflated totals. | Validate TLC service partitions, keep direction/category separate, document distinct-trip semantics. |
| Historical TLC file vintage unknown | Critical | Current file `Last-Modified` is not the original first-publication date; revisions can alter old labels. | Use the explicit 150-day assumed lag for historical simulations, log first-seen dates prospectively, and avoid claiming reconstructed historical vintages. |
| TLC timestamp timezone unspecified in inspected dictionary | Medium | Naive Parquet timestamps cannot safely be converted from UTC. | Treat as reported New York local wall-clock dates with a quality flag; seek official clarification before hourly modeling. |

See [forecasting problem](FORECASTING_PROBLEM.md) for the operational issue-time decision. Severity describes potential effect if uncontrolled, not a measured defect in the underlying source.

## Phase 12 artifact availability controls

| Risk | Evidence | Control / remaining work |
|---|---|---|
| Model fitted after historical issue | 147 frozen 2025 station rows; 45 also have a later training cutoff | New preflight rejects future fit; preserve frozen rows and exclude them from eligible metrics. |
| Legacy artifact creation unknown | Phase 6 joblib metadata has nominal fit date but no actual completion/creation instant | Legacy adapter marks unknown; prospective issuance cannot pass without new timestamped artifacts. |
| Preprocessing and normalization lineage | ElasticNet imputer/scaler fit inside pipeline; per-series medians fit from training labels; HistGradientBoosting/LightGBM fitted estimators and scales saved together | Explicit preprocessing manifest and training-label vintage required; historical creation time remains unverified. |
| Calibration residual availability | Phase 8 v2 removed 147 future-fit 2024 residuals per phase, but policy artifact creation and each residual's full source vintage are not proven | Keep v2 frozen; future calibration manifests must carry residual prediction and label provenance. |
| 2026 capture used for earlier midnight | November 27 afternoon UTC source snapshots postdate November 27 New York midnight | Prospective gate compares actual retrieval and availability instants to issue. |
| `request_source` population ambiguity | June–September field varies; TLC dictionary does not define it | Keep current targets and sensitivity; require publisher clarification before a new target rule. |

## Phase 4 implemented controls

- At midnight issue date T, all seven horizons share one history snapshot. No target-date or intermediate forecast-day observed value enters that snapshot. Future-data perturbation tests verify this for both protocols.
- Protocol A exposes prior-day complete demand only and is labeled hypothetical. Protocol B requires all TLC source partitions to meet the month-end-plus-150-day rule; the MTA 28-day scenario is separate and configurable. Both are assumptions, not reconstructed historical release vintages.
- The 2022-01-01 partial TLC drop-off keys remain in labels with `label_eligible=false` and never enter history. No missing observation is filled with zero.
- Full-history normalization, station ranking, airport aggregates, contemporaneous cross-series actuals, observed weather, flight outcomes, and post hoc event variables are absent. `feature_registry.csv` excludes labels and split metadata from predictor selection.
- Target-year splits and per-row fitting cutoffs are stored separately from issue date. Later model code must enforce them during fitting; the Phase 4 tables alone do not prevent misuse of a label column.

## Phase 5 verified controls

- B0–B3 reference dates are checked against their source-specific assumed release policies for every saved forecast. B4 fits only labels available by its monthly fit date and only through the permitted validation/test training boundary.
- The benchmark selector accepts 2024 validation rows only, compares candidate models on common origin/horizon/target keys, and requires 95% coverage. The selected policy JSON is written before 2025 predictions are constructed.
- Tests perturb future observations and a pre-issue but unpublished TLC observation. Earlier simple forecasts and the appropriate Ridge fit remain unchanged. Prediction-level reference dates, release dates, fit dates, training-row counts, coverage, and missing-prediction status are saved.
