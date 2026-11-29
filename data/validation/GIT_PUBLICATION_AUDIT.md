# Git publication audit — 28 November 2026

## Starting state and recovery

- Branch: `main`; starting HEAD and fetched `origin/main`: `f62ac8e7e70c84147f3e18d58d70d0ab448c8ba2`. Neither side was ahead. No unmerged entries, submodules or tracked LFS pointers were found.
- Starting working tree: 6 modified tracked files, 806 untracked files, 9,358 ignored files; no staged changes. The untracked set included 778 local prospective run files and 28 public source, policy, test or document candidates.
- Recovery copy outside Git: a sibling folder named `nyc-holidaypulse-publication-backup-20261128-222914`. Its Git bundle was verified; it also contains the tracked patch, full tracked/untracked/ignored inventories and copies of all 806 starting untracked files. This location is local and is not a publication artifact.

## Publication classification

- **Publish — data and quality contracts:** `src/phase11b_sources.py`, `src/build_2026_targets.py`, `src/build_current_2026_targets.py`, `src/capture_prospective_sources.py`, `src/forecast_issue_preflight.py`, `src/prospective_pipeline.py`, `src/dry_run_prospective_forecast.py`, `config/prospective_policy_v1.json`, `tests/test_phase14a_pipeline.py`, Phase 14A validation summary and associated prospective architecture, model, feature, freshness and calibration documents.
- **Publish — issuer infrastructure:** `src/issue_prospective_forecast.py`, `src/prospective_issuance.py`, `config/prospective_issuance_policy_v1.json`, `tests/test_phase14b_issuer.py`, `tests/test_phase14c_issuance.py`, Phase 14B/14C validation summaries and issuer protocol, output contract, schema, authorization, recovery, command and approval documents. Tests issue only against isolated synthetic inputs.
- **Publish — documentation and boundary:** `.gitignore`, `README.md`, `PROJECT_PLAN.md`, `docs/2026_IMPLEMENTATION_ROADMAP.md`, `docs/2026_MODEL_READINESS.md`, `docs/DECEMBER_2026_FORECAST_RUNBOOK.md`, and this audit. The runbook and readiness text now distinguish the Phase 14B disabled issue path from the Phase 14C owner-gated implementation.
- **Already on remote:** Phase 13 frozen evaluation, Phase 15A/15A.1 dashboard source, reporting export, tests, screenshots and documentation. No new dashboard code or generated reporting data is staged.
- **Keep local:** all `data/prospective/v1/` acquisition, feature, model, target, dry-run and rehearsal outputs; the authorization request; raw source captures; processed Parquet; local models, caches, environment files, Node modules and build/test artifacts. The prospective directory is ignored explicitly. The 778 starting local run files remain on disk.
- **Sensitive excluded:** the operational authorization request and every local prospective model, training-label, source and rehearsal record. Read-only inspection found no approval file, issuance ledger or issued package. No approval, issuance or recovery command was run.
- **Unresolved:** none among the selected public files. Unpublished prospective run artifacts require separate owner review before any future public release.

## Integrity and validation

- Frozen artifact registry: 95 of 95 SHA-256 values matched. Phase 13 policy hash: `3b8074bfe12c8120806f0ece24e9bed765c02a831614c93bb886e145cc011ab2`; prediction hash: `a1c8c1ac2baf1c1b8d96974a7c104be5f5bc12cc6c6ec28c5cd147cbf8611403`.
- 2026 targets: 80 checks passed, 2,388 canonical rows; 1,092 passing TLC and 1,279 passing MTA rows. Reporting: 62 checks passed. No frozen target or prediction artifact was edited.
- Python: `python -m pytest -q` — 189 passed. Dashboard: `npm.cmd ci` succeeded, 0 audit vulnerabilities; `npm.cmd test` — 6 passed; `npm.cmd run test:e2e` — 9 passed; `npm.cmd run build` — succeeded. The build reported an existing main JavaScript chunk size warning.
- `.gitignore` now excludes all `data/prospective/**`; reviewed public source, tests, policies and documentation remain eligible for Git. No tracked prospective operational file was found.
- Publication staging inspection: explicit file allowlist, staged patch and file sizes reviewed; no operational prospective path, database, raw data, executable binary, credential pattern or local absolute machine path selected. `git diff --check` and staged whitespace check passed.

The dashboard remains a static historical and simulation interface. No genuine issue, live service, GitHub Pages deployment or remote history rewrite is claimed by this audit.
