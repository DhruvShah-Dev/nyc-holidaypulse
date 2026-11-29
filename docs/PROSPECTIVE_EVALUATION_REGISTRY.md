# Prospective evaluation registry contract

No genuine prospective forecast is registered in Phase 14B. `data/prospective/v1/rehearsals/` is excluded from historical and prospective score tables and the public dashboard. The immutable run ID, actual issue commit UTC/New York instants, `prospective_next_full_day_v1` convention, model/policy/source hashes, feature schema and target dates will be required for any future issued registry entry. A historical simulation uses its separate midnight convention and assumed-availability protocol and cannot be promoted into this registry.

After a genuine issue, append actual labels only when newly captured sources pass the target quality contract. Join on series, target date and unit, retaining the exact issued point and its hash. Record label capture and eligibility time. Do not score missing or incomplete days as zero. Store interval status `unavailable` until an independent calibration artifact passes issue-time provenance; do not report interval coverage for this run. Track WAPE/MAE/bias by family, series, horizon, target-date window and issue convention, with missing-label counts. A later evaluation must not edit the forecast package.

## Phase 14C implementation

The append-only SQLite issuance registry and immutable package verifier are implemented. See [registry schema](PROSPECTIVE_REGISTRY_SCHEMA.md). No genuine issued forecast was created during Phase 14C validation; future evaluations remain separate from issued bytes.
