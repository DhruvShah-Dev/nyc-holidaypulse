# Phase 14C validation — November 27, 2026, America/New_York

## Implementation

`src/issue_prospective_forecast.py` retains the real-clock rehearsal and now exposes preparation, explicit approval, genuine issue, recovery and verification commands. `src/prospective_issuance.py` binds an immutable request hash to the local owner account, policy, model, preprocessing, source snapshots, pinned manifest bytes, feature schema, exact date grid and a short window. Approval is a separate exclusive file creation and cannot be inferred from preparation or rehearsal. This local-account control and host clock are not independent identity or timestamp attestation. No secret is embedded or checked into Git.

The genuine path was exercised only with isolated synthetic inputs. It uses the shared Phase 14B forecast calculation, validates all rows and preflights, rechecks dependencies and chronology, and writes a new checksum package. A SQLite transaction serializes issue attempts and makes the registry row authoritative. Database triggers reject updates and deletes of issued rows. Orphan packages are quarantined, never promoted or backdated. An identical committed retry returns its issuance identity without new predictions. Failed attempts have separate audit rows and may retry under a still-valid approval. All genuine output bounds are null and interval status is `unavailable`.

## Actual-clock non-issued rehearsal

- Run ID: `20261128T021114427976Z-8f1221c5`.
- Start: `2026-11-27T21:11:14.427976-05:00`; audit completion: `21:11:39.839382-05:00`; non-issued package commit: `21:11:46.831517-05:00`.
- Model: `model:20261128T014455920397Z-f47f4fd2`; convention: `prospective_next_full_day_v1`.
- Latest TLC September snapshot `tlc-2026-09-67124647c645f8b53d19`, captured `2026-11-27T20:28:56.885111Z`; latest eligible service date September 30, age 58 days against 180-day project gate.
- Latest MTA November snapshot `mta-2026-11-2c04f00642a0f46e86af:ead62a430c8c`, captured `2026-11-27T20:27:21.633144Z`; latest eligible service date November 19, age 8 days against 35-day project gate.
- 56 rows, 56 feasible preflights, 0 failures, 0 median fallbacks; all 56 points use the latest eligible same-weekday reference. All prediction bounds null; interval status `unavailable`.
- Package size 267,537 bytes; command runtime 32.52 seconds. Records and audit SHA-256 matched the manifest. This package is explicitly **NON-ISSUED REHEARSAL — NOT PROSPECTIVE EVIDENCE**.

Freshness thresholds are project governance rules, not provider guarantees or proof of forecast accuracy. TLC September coverage may be less representative of late-November demand. No real-time TLC feed was assumed.

## Validation

- Phase 14C, 14B and Phase 12 focused tests: 61 passed, 0 failed after the final timestamp and midnight changes.
- Full repository suite after the final timestamp and midnight changes: 187 passed, 0 failed in 88.56 seconds.
- `python src/validate_2026_targets.py`: 80 passed, 0 failed; 2,388 canonical target rows.
- `python src/validate_2026_forecasting.py`: Phase 13 policy SHA-256 `3b8074bfe12c8120806f0ece24e9bed765c02a831614c93bb886e145cc011ab2`, prediction SHA-256 `a1c8c1ac2baf1b8d96974a7c104be5f5bc12cc6c6ec28c5cd147cbf8611403`, five critical frozen hashes matched.
- All 95 paths in `data/validation/phase12/all_frozen_artifact_hashes_v1.json` matched their recorded SHA-256. The latest rehearsal records and audit matched its manifest.
- Zero real issued package directories, no real issuance ledger, and no approval files existed at final inspection. No live dashboard, historical evaluation, publication, deployment, schedule, commit or push was changed by Phase 14C.

## Owner action and limit

The owner must refresh and review source and target state, run a fresh rehearsal, prepare and inspect the exact authorization request, explicitly approve its SHA-256 under the local account, and deliberately run `issue <request-id>` within the allowed window. Then verify the committed ledger and package. Phase 14C implementation did **not** execute a genuine issue command on real inputs. The declared microsecond issue timestamp is sampled at the final commit boundary; SQLite commit is authoritative for state. Physical commit time is not externally attested.

**Verdict: READY FOR OWNER-APPROVED ISSUANCE**, subject to fresh inputs and explicit owner approval at the first genuine run.
