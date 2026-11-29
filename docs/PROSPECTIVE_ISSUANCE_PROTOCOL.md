# Prospective issuance protocol — Phase 14B

**Phase 14C update:** The issuer now has `prepare-authorization`, `approve-authorization`, `issue`, `recover` and `verify` commands. The genuine path requires a separately reviewed, exact-hash owner approval and a unique SQLite ledger commit. No real issue was run during Phase 14C. See [owner authorization](PROSPECTIVE_OWNER_AUTHORIZATION.md) and [transaction recovery](ISSUANCE_TRANSACTION_AND_RECOVERY.md). The Phase 14B description below is retained as design history.

The executable `src/issue_prospective_forecast.py` originally had two explicit modes. `rehearse` uses the host's aware UTC clock and writes only under `data/prospective/v1/rehearsals/`. In Phase 14B, `issue` exited without writing. Historical simulations use the Phase 13 pipeline and never enter this lifecycle.

The rehearsal lifecycle is `PREPARING → PREFLIGHT_PASSED → PREDICTIONS_VALIDATED → committed non-issued rehearsal`. Errors transition to `FAILED` and leave a separate failure audit. `ISSUED` is reserved for a future genuine issuer after validation and atomic commit. Stage directories cannot be treated as committed packages. A run ID is unique per attempt; an existing destination is rejected. Retrying a failed attempt uses a new ID. A future genuine issuer must return the immutable existing identity for an identical idempotency key, reject a changed payload under that key, and never alter prior predictions.

The versioned convention is `prospective_next_full_day_v1` in `config/prospective_issuance_policy_v1.json`. The run executes at its real timestamp. Horizon 1 targets the next New York calendar date; horizon 7 targets seven local calendar dates later. This matches complete daily taxi-trip and subway-entry targets. The Phase 4 historical midnight convention retains issue date plus horizon minus one. Calendar arithmetic uses New York civil dates across daylight-saving changes. Dashboard metadata and any future evaluation must carry this convention explicitly; the existing dashboard remains historical and unchanged.

At run time, the issuer verifies original source bytes, source manifest checksums, current target vintage, the fitted model and identity preprocessing hashes, training-label manifest, policy, schema, feature snapshots and Phase 12 row preflights. It rejects newly captured source coverage that was not transformed into quality-gated targets. Before atomic rename, it rehashes every dependency without the Phase 14A cache and rechecks the pinned source, policy, model and target manifests. The package has records, audit, checksum manifest, dependency hashes, software versions and an explicit non-issued status. The manifest's commit timestamp is the actual final package time. No field claims an issuance timestamp.

The point rule is B1 latest eligible same-weekday label. If none exists, it reads the weekday median saved in the fitted model, which was calculated from the latest 364 eligible training days per series at fit time. It is static until a new model version is fitted. No post-fit label is silently added to that median. No interval exists; all four bound fields are null and the interval status is `unavailable`.

## Owner authorization checklist for a later release

1. Review the new issue-capable implementation, authorization mechanism, tests and immutable/idempotent package semantics in a separate phase.
2. Approve the actual next-full-day convention and the versioned freshness hard gates; approve any changed schedule or calendar range.
3. Capture current official sources, transform new eligible targets, refit a new immutable model if labels changed, and review lineage, hashes, quality and reference ages.
4. Run a fresh actual-clock rehearsal; inspect all row preflights, interval status, package checksum and failure audit.
5. Explicitly authorize one controlled genuine run with a separate authorization artifact tied to the exact policy, model, source manifests and issue window. A CLI argument is insufficient.
6. Verify the committed issue record before any separate dashboard publication or evaluation registration.

No genuine run, scheduling, dashboard publication or forecast evaluation is authorized by Phase 14B.
