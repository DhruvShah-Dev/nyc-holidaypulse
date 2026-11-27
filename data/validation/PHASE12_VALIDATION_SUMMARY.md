# Phase 12 validation summary — November 27, 2026

The versioned artifact manifest and fail-closed preflight are implemented in `src/forecast_issue_preflight.py`. The read-only audit writes evidence to `data/validation/phase12/`. No model was trained, no new forecast generated, and no old forecast, champion policy, corrected interval policy, or v2026 target changed.

## Reconciliation

- Frozen selected-champion 2025 test rows: **40,544**. Proven nominal model-fit-after-issue rows: **147** (63 recent-data, 84 publication-aware), with **45** also having training cutoff after issue. The 2024-12-26 through 2024-12-31 origins and four station series are affected. The horizon-7 subset has 42 rows across protocols; **24** are publication-aware dashboard rows.
- No additional provable timing violation appears in stored fit/cutoff/reference date fields. Other historical rows have incomplete artifact/source provenance and cannot be certified as prospective issuances.
- Recomputed all-horizon station WAPE, all rows → without proven violations: recent-data **6.7143% → 6.6448%**; publication-aware **6.4316% → 6.3487%**. Airport metrics are unchanged. See `phase12/2025_boundary_summary_v1.json` and the row audit.
- Original Phase 7 residuals included 147 future-fit 2024 station predictions per phase; corrected Phase 8 v2 excludes them and retains 13,405 diagnostic and 35,805 locked calibration rows. The v2 method and outputs remain frozen. Actual calibration artifact creation and full residual source vintages remain unknown.

## 2026 sources and targets

- Recomputed **20/20** captured source-object/page SHA-256 values, including the full August TLC digest `6683a025443afcbb28ac4f238fcbb6334767dc69fab4a16b1eb16a78dcd013cd`. The truncated narrative string did not affect the manifest.
- Captured November 27 afternoon UTC snapshots cannot support a genuine November 27 00:00 New York issue. The assumed historical publication schedule is retained only for labeled retrospective simulation.
- At a November 27 scenario issue date, Protocol A's D+1 rule yields 1,092 TLC and 1,279 MTA eligible captured labels; Protocol B's TLC month-end+150d and MTA D+28d rules yield 724 TLC and 1,203 MTA. These are simulated label-availability counts, not prospective forecast approvals.
- Canonical rows: **2,388**, with **2,371 eligible** and **17 ineligible**. The latter comprise four TLC October keys and 13 MTA station-days (nine missing-hour, four ambiguous fall DST). These flags were preserved. No Thanksgiving November 26 actuals are present.
- `request_source` monthly/all and airport-endpoint nulls and values are in `phase12/request_source_profile_v1.json`. The field remains undefined in the official yellow-taxi dictionary; no target rule changed.

## Validation runs

- Phase 12 adversarial tests: **17 passed, 0 failed**.
- Repository suite: **124 passed, 0 failed**.
- `src/validate_2026_targets.py`: **80 passed, 0 failed**; 1,096 TLC rows, 1,292 MTA rows, 2,388 canonical rows.
- `src/validate_sources.py`: completed successfully; **48** historical TLC files / **167,858,646** trip rows and **5,844** MTA station-days checked. It reports 407 airport pickups outside named TLC partitions and 19,898 inverted trip times in the historical raw data; these are existing source-quality findings, not Phase 12 mutations.
- Final SHA-256 comparison: **95/95** files across the frozen forecasts, reporting, feature, model and static dashboard trees matched `phase12/all_frozen_artifact_hashes_v1.json`. The five acceptance-critical files also match `phase12/frozen_hashes.json` (selected point predictions, champion policy, corrected calibration policy and intervals, v2026 canonical targets).

## Remaining blockers and Phase 13

Legacy model, preprocessing, threshold and calibration artifacts lack exact fit-completion, creation and availability timestamps and complete per-label/source-vintage manifests. Historical first-publication evidence is absent. `request_source` semantics need TLC clarification before any new target-population rule. The recommended boundary handling is to exclude unrepairable rows from eligible metrics while preserving frozen predictions; a prior eligible model can be evaluated later as a new versioned simulation. Phase 13 may implement timestamped artifact production, source-vintage capture, versioned boundary repair, independent calibration and separate retrospective 2026 scoring, followed by a prospective readiness decision. No Phase 13 work was performed.
