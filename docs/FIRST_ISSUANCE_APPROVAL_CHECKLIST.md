# First genuine issuance — owner checklist

1. Capture official TLC/MTA source state, build a new quality-gated target vintage if coverage changed, and fit a new immutable model if the approved training labels changed. Review the source, training-label and preprocessing manifests.
2. Run `python src/issue_prospective_forecast.py rehearse`. Inspect all 56 preflights, source history ages, point methods, null interval bounds, warnings and package checksums. The rehearsal is never prospective evidence.
3. Run `python src/issue_prospective_forecast.py prepare-authorization`. Review every field in the request JSON, especially the next-full-day target grid, issue window, exact source hashes and policy. If a source or target changed, prepare a fresh request.
4. Explicitly approve the exact request: `python src/issue_prospective_forecast.py approve-authorization <id> <sha256>`. This local-account control is not independent identity proof.
5. Within the approved window, deliberately run `python src/issue_prospective_forecast.py issue <id>`. This is the **first genuine issuance action** and was not executed in Phase 14C.
6. Run `python src/issue_prospective_forecast.py recover`, inspect the committed ledger identity and run `python src/issue_prospective_forecast.py verify --package <issued-path>`. Keep the package and ledger together. Evaluation and dashboard publication are separate later decisions.
