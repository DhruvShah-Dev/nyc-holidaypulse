# 2026 forecast generalization — Phase 13

**Planning date:** November 27, 2026 (America/New_York). **Experiment:** 2026 out-of-time historical simulation using currently captured source vintages and explicit availability assumptions. The controlling [policy](../data/forecasts/evaluation_2026/v1/evaluation_policy.json) was frozen before 2026 scoring; SHA-256 `3b8074bfe12c8120806f0ece24e9bed765c02a831614c93bb886e145cc011ab2`. The original 2025 predictions, policy, and report metrics remain frozen.

## Executive summary

The saved Phase 6 policy has mixed 2026 performance. At the primary horizon 7, Protocol A WAPE is **15.25% for airport trips** and **8.68% for station entries**; Protocol B is **18.82%** and **9.07%** respectively. These are separate units, never a combined demand total. Several frozen simple references beat the saved advanced station estimators on exact matched forecast keys. The most pronounced difference is recent-data station 610: the selected model is **12.65% WAPE** against its frozen B1 benchmark's **8.24%**. Publication-aware station 225's selected model is **15.37%** against the B4 monthly recipe's **9.42%**, but the B4 fit schedule uses later eligible labels than the saved January 2025 estimator. These results warrant investigation; they do not authorize 2026-based champion reselection.

All Track A selected forecast rows passed historical-simulation preflight under the declared assumptions. This is **not** evidence that the forecasts existed at their simulated issue times. Current source files were captured November 27, and historic first-publication vintages are unavailable. Genuine prospective issuance remains **blocked**.

## Coverage and historical simulation limits

The eight stable series use 2022–2025 original validated labels and versioned 2026 targets. The 2026 TLC complete range is **January 1–September 30** (1,092 eligible series-days); four October 1 boundary keys are excluded. The MTA capture reaches **November 19** (1,279 eligible station-days); nine missing-hour and four ambiguous fall-DST days are excluded. No unavailable value is zero-filled or interpolated. Thus the 2026 Christmas and New Year holiday windows are unobserved, and Thanksgiving November 26 has no actual. Horizon 7 first targets January 7 because the frozen estimator predates all 2026 issues. The full grid and monthly/source/quality coverage are in `data/forecasts/evaluation_2026/v1/`.

Protocol A assumes complete observations D+1. Protocol B assumes TLC latest required reporting month end +150 days and MTA D+28. Source availability is an assumption for historical reconstruction, while actual acquisition is November 27. A target may be present as an offline actual without being available to an origin's history features. Predictions are scored only where a verified label, complete coverage, finite prediction, and `issue_feasible` simulation preflight coincide.

## Frozen Track A policy and results

The Phase 6 choices remain intact: deterministic frozen B1/B3 references where selected, and five saved 2025 station estimator files where selected. Their hashes match the frozen policy manifest. Reconstructed historical station training row counts and cutoff dates match embedded metadata: 30,604 Protocol A and 29,848 Protocol B rows, with latest assumed availability January 1, 2025. Saved estimator and fitted preprocessing values are reused; no 2026 outcomes enter fitting. The Phase 12 preflight accepted every selected row. It is a scenario feasibility result, not a prospective provenance certificate.

| Protocol | Family | Horizon-7 scored forecasts | WAPE | Week-block 95% descriptive interval | Mean signed bias |
|---|---|---:|---:|---:|---:|
| A, recent-data | Airport taxi trips | 1,068 | 15.25% | 13.52–17.24% | +197 trips |
| A, recent-data | Station entries | 1,251 | 8.68% | 7.82–9.54% | −3,497 entries |
| B, publication-aware | Airport taxi trips | 1,068 | 18.82% | 16.61–20.94% | +386 trips |
| B, publication-aware | Station entries | 1,255 | 9.07% | 8.23–9.98% | −4,634 entries |

The interval uses 400 seeded calendar-week block resamples (39 taxi and 46 station blocks). It describes sampling variation under this scenario and does not correct source-vintage or policy-selection uncertainty. Total eligible horizon-7 selected rows are 5,072; 4,642 are scored. The remaining rows are outside source coverage or fail label/prediction completeness. No selected Track A row was preflight-rejected. At all horizons, 16,429 Protocol B and 16,395 Protocol A selected rows are scored, with separate family results in `family_metrics.csv`.

### Series and horizon detail

| Series | A horizon 1 | A horizon 7 | B horizon 1 | B horizon 7 |
|---|---:|---:|---:|---:|
| JFK drop-offs | 20.35% | 20.35% | 20.35% | 20.35% |
| JFK pickups | 12.61% | 12.48% | 19.68% | 19.92% |
| LGA drop-offs | 16.75% | 16.62% | 16.75% | 16.62% |
| LGA pickups | 17.24% | 17.38% | 17.24% | 17.38% |
| Station 225 | 8.68% | 8.44% | 15.44% | 15.30% |
| Station 607 | 7.17% | 7.06% | 7.73% | 7.60% |
| Station 610 | 12.78% | 12.54% | 11.31% | 11.10% |
| Station 611 | 6.76% | 6.65% | 6.67% | 6.61% |

These are WAPE values. Complete horizon 1–7 WAPE, MAE, RMSE, bias, coverage, monthly splits and counts are saved in the corresponding CSV outputs. Horizon comparisons use different eligible origin/target sets near coverage boundaries; small changes should not be read as horizon effects without matched keys.

## Seasonal baseline comparison

The frozen Phase 5 benchmark is the same rule as Track A for all four airport series and recent-data station 225. For advanced-selected stations, exact matched all-horizon keys show selected minus benchmark WAPE differences of **+5.96 points** for B station 225 (B4 monthly Ridge), **+1.03** for B station 607 (B3), **−0.02** for B station 610 (B1), **+1.56** for B station 611 (B3), **+0.09** for A station 607 (B1), **+4.41** for A station 610 (B1), and **+0.22** for A station 611 (B1). Positive means the saved selected model has more error. B4 is a reconstructed monthly fit and rejects first-of-month midnight issues under preflight; both methods are compared only on the remaining common keys. B0–B3 candidate rows are retained as diagnostics; no 2026 winner is selected.

## Track B: hypothetical January 2026 refit

Using the original selected station configurations, a separate January 1, 2026 refit uses only prior-period labels assumed available by that fit date: 2022–2025 targets, never January–September 2026 outcomes. Its new model files live under `v1/refit_models/` and carry distinct hashes and training-vintage checksums. The simulated fit completes after midnight on January 1, so **98 first-day issue rows** are preflight-rejected across the two weight variants; later issues are feasible. These files were actually created November 27, 2026, so this is a hypothetical reconstructed fit rather than an archived January artifact. Track B and Track A have different training schedules and are not treated as a same-schedule model contest.

Horizon-7 row-weighted Track B WAPE by selected station: Protocol B 225 **9.99%**, 607 **5.41%**, 610 **7.60%**, 611 **5.28%**; Protocol A 607 **5.45%**, 610 **7.43%**, 611 **4.65%**. Taxi choices are deterministic and have no separate fitted Track B estimator. Refit scores remain exploratory because January source capture was not archived and the simulation assumes historical release dates.

## Target-date weighting sensitivity

The target-date-balanced formula gives each eligible `(series_id,target_date)` the same total training influence before family normalization: each repeated row gets `1 / number of eligible rows for that label`, then all weights are divided by their mean. Both supported estimators take sample weights; training-only series medians normalize targets. At horizon 7, balance changes WAPE versus the row-weighted hypothetical refit by **+0.25, +0.13, +0.29, −0.16 points** for B stations 225/607/610/611, and **−0.10, −0.33, +0.19** for A stations 607/610/611. Effects are mixed. The 2026 outcomes used to examine this sensitivity make it exploratory evidence, not independent future validation. Horizon-level results are in `refit_weight_horizon_metrics.csv`.

## Demand drift and source quality

Matching 2025 and 2026 month × weekday cells, observed taxi daily means are lower by approximately **15.1% JFK drop-off**, **12.0% JFK pickup**, **10.9% LGA drop-off**, and **10.8% LGA pickup**. Station means are higher by **7.7% at 225**, **3.0% at 607**, **4.8% at 610**, and **1.6% at 611**. Median within-cell variance ratios are 0.83–1.18 for taxi and 1.20–1.64 for stations. These are descriptive comparisons of available records, not causal demand shifts. The 2026 TLC `request_source` field has no verified business meaning and may reflect source-population changes. The station 2026 hourly quality gate is stronger than the historical aggregate evidence, so apparent station differences also have comparability limits. High station 610 error coincides with some excluded source days, but the scored errors are on eligible days; no causal link is established.

## Interval calibration

The corrected Phase 8 U1 quantiles are frozen, but their calibration residuals came from earlier fitted model versions and lack complete issue-time model, label-vintage, and artifact chronology needed by the Phase 12 residual preflight. There is no certifiable inherited 2026 interval policy under this contract. No 2026 quantile was adjusted or fabricated; empirical 2026 interval coverage and width are **unavailable**. Point results above remain valid only as historical simulations.

## Prospective readiness and Phase 14

**Verdict: blocked for a genuine future forecast.** A production candidate needs real time-stamped source snapshots; source-quality eligibility; a completed, timestamped fit; persisted preprocessing and feature schema; versioned model and optional independently eligible calibration; fail-closed issue preflight; and immutable, hashed output. The existing saved models do not establish real creation/fit/source chronology, and current 2026 source files were first captured November 27. The `request_source` population question, MTA partial days, and DST ambiguity remain unresolved; they must stay visible in coverage.

Before the **December 19** horizon-7 Christmas opportunity: (1) capture fresh official TLC/MTA sources with actual retrieval and byte hashes, (2) decide and document source population comparability without silently changing target rules, (3) fit and persist a new versioned model/preprocessor from labels genuinely available before issue, with per-label vintage lineage, (4) run a dry-run prospective preflight using the real midnight issue clock and source-quality gate, (5) add independently eligible calibration only if its residual chain passes, and (6) record an immutable forecast only after all gates pass. December 25 and 26 are the corresponding first horizon-7 New Year's Eve and January 1 opportunities, not commitments to issue. Phase 13 generated no future forecast and made no deployment or publication.
