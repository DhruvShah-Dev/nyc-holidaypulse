# Prospective feature contract v1

The registered schema fingerprint covers `series_id`, target date, weekday and horizon. A feature snapshot stores the actual proposed issue UTC instant, local origin date, target date, horizon, latest contributing target date, latest contributing source availability instant, all contributing source snapshot IDs, fingerprint, creation instant, and SHA-256. The point rule reads the latest source-eligible same-weekday observation; its fitted fallback uses train-only medians. Calendar weekdays are known ahead.

Feature creation is allowed only before the proposed issue instant. Every contributing source object must have an actual retrieval instant no later than the issue. A future actual target, unverified live demand, completed-flight outcome, future weather, or full-period scaler is ineligible. MTA source-day quality must be `observed_full_hours`; TLC must have `complete_required_files`; any null demand is excluded. Missing observations are never zero-filled. The model and preprocessing schema must match the feature fingerprint.

Historical simulations retain their assumed source-release rules and midnight issue convention. The prospective path uses `actual_snapshot` and an explicit 09:00 local schedule. The dry-run feature files are audit artifacts, not issued forecast outputs.
