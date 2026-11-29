# Phase 14B validation — November 27, 2026, America/New_York

## Actual-clock integration rehearsal

The final run started **2026-11-27 20:56:32.378164 EST** (`2026-11-28T01:56:32.378164Z`), validated its payload at 20:57:05 EST and committed a non-issued rehearsal package at approximately **20:57:12.379573 EST**. Run ID: `20261128T015632378164Z-8daffcb9`. Its package is `data/prospective/v1/rehearsals/20261128T015632378164Z-8daffcb9/` and carries the exact status **NON-ISSUED REHEARSAL — NOT PROSPECTIVE EVIDENCE**. The host clock supplied the timestamps; none was a proposed future issue time. No `ISSUED` transition or genuine forecast file was created.

The next-full-day policy produced 56 rows across eight series and seven horizons. All 56 row preflights were `issue_feasible`; all 56 used the latest eligible same-weekday B1 reference, with zero weekday-median fallbacks. Each row has a finite nonnegative point, correct family unit, unique key, future local target date, matching feature/policy schema and no actual label. All 80% and 90% bounds are null; interval status is `unavailable` because no independent eligible calibration policy exists. The package is 267,537 bytes. Its records and audit hashes match the manifest; 174 dependency hashes are recorded. Measured wall time was 40.19 seconds, including 24.705 seconds for initial source byte verification and a final uncached dependency verification. These are local measurements, not an SLA.

## Source and model reference

The loaded model is `model:20261128T014455920397Z-f47f4fd2` (SHA-256 `faefdd87237358116e6a8d4186cd9c952bcc98e750c861bfae955f427904e001`), with preprocessing SHA-256 `f0fceaa20d8e47cdcf2d440bc9739a87ed71ef8a15c2a286df8e8d571cc721c1`. The training manifest contains 14,057 eligible labels and was verified against its stored hash. The model completed at `2026-11-28T01:44:55.920397Z`, before this rehearsal. The model and preprocessing are development-selected, not blind 2026 evaluation evidence. The weekday-median fallback is static in this fitted model.

| Series | Latest eligible service date | Age at run | Latest snapshot ID | Source capture UTC | Same-weekday reference |
|---|---|---:|---|---|---|
| JFK pickup | 2026-09-30 | 58 days | `tlc-2026-09-67124647c645f8b53d19` | 2026-11-27T20:28:56.885111Z | All seven horizons |
| JFK drop-off | 2026-09-30 | 58 days | same TLC snapshot | same | All seven horizons |
| LGA pickup | 2026-09-30 | 58 days | same TLC snapshot | same | All seven horizons |
| LGA drop-off | 2026-09-30 | 58 days | same TLC snapshot | same | All seven horizons |
| MTA 225 | 2026-11-19 | 8 days | `mta-2026-11-2c04f00642a0f46e86af:ead62a430c8c` | 2026-11-27T20:27:21.633144Z | All seven horizons |
| MTA 607 | 2026-11-19 | 8 days | same MTA snapshot | same | All seven horizons |
| MTA 610 | 2026-11-19 | 8 days | same MTA snapshot | same | All seven horizons |
| MTA 611 | 2026-11-19 | 8 days | same MTA snapshot | same | All seven horizons |

Every row also records its exact contributing reference date and source IDs. September 2026 is the latest covered TLC month; November 19 is the latest MTA observed service date. Snapshot capture recency is separate from observation age. All latest labels have `pass` quality and eligible complete coverage. The project hard gates are 180 days for taxi and 35 for stations; neither is exceeded. The September taxi boundary and unresolved `request_source` comparability remain relevance risks, not fabricated integrity failures. Freshness is checked again for any later run.

## Verification and limits

Phase 12/14A focused tests passed 30/30 after the convention change. The **final full suite passed 162/162** after the final manifest pin and coverage check. The tests cover malformed records, duplicate or missing grid, negative/NaN predictions, actual leakage, interval misuse, timezone and DST calendar arithmetic, interrupted package, overwrite, changed source bytes and changed manifest before commit. Phase 12 tests cover future fit/artifact/source chronology and schema/provenance failures. Existing Phase 11B tests cover incomplete target and TLC boundary exclusions. The dedicated 2026 source/target validator passed **80/80** checks: 2,388 canonical rows, including 1,092 passing TLC and 1,279 passing MTA targets.

All **95/95** files in `data/validation/phase12/all_frozen_artifact_hashes_v1.json` match their recorded SHA-256 values. The five critical frozen hashes also match. The Phase 13 evaluation policy is still `3b8074bfe12c8120806f0ece24e9bed765c02a831614c93bb886e145cc011ab2`. No historical policy, 2026 evaluation result or dashboard artifact was changed by this phase. No publication, schedule, commit or push occurred.

**Remaining blocker:** The `issue` mode is intentionally disabled in Phase 14B. A separately reviewed issue-capable release must implement and test owner-bound authorization, actual final-commit issuance time, genuine immutable/idempotent issue packaging and registration. The owner must complete the checklist in `docs/PROSPECTIVE_ISSUANCE_PROTOCOL.md` before any first genuine run. The current rehearsal cannot be promoted to prospective evidence.

**Verdict: BLOCKED — SPECIFIC ISSUANCE REQUIREMENTS.**
