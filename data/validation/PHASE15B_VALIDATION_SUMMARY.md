# Phase 15B validation summary

Local release gate: source prepared, no commit or deployment.

| Check | Result |
|---|---|
| `npm ci` and dev dependency audit | Passed; 131 packages audited after adding axe, 0 reported vulnerabilities |
| `npm test` | 9/9 tests passed |
| `npm run build` | Passed; TypeScript and Vite production output |
| `npm run test:e2e` | 18/18 Chromium tests passed across desktop, tablet, mobile; includes 3 axe audits |
| `python -m unittest discover -s tests -p test_public_dashboard_contract.py -v` | 4/4 passed |
| `python tests/check_dashboard_dist.py` | 12-file allowlist passed; no source maps |
| `python -m pytest -q` | 193/193 passed in 126.43 seconds with local frozen artifacts |
| `git diff --check` | Passed; Git line-ending conversion warnings only |

Frozen SHA-256 verification: 5/5 Phase 12 manifest files and 3/3 Phase 13 export-lineage files matched local artifacts. The 2026 horizon-7 WAPE reconciled at A taxi 15.25%, A station 8.68%, B taxi 18.82%, B station 9.07%; 2025 issue-feasible Protocol B reconciled at taxi 8.67% and station 6.36%. The dashboard does not include 2026 intervals or prospective rehearsals.

The production artifact contains `index.html`, 3 bundled CSS/JS assets and exactly 8 approved reporting JSON files. No private request, token, ledger, model binary, raw Parquet, database, source response, credential or log file was found in `dist`. CI has not yet run remotely; Pages settings and live delivery remain unverified.
