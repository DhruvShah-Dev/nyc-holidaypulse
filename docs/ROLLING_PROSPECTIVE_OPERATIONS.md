# Rolling seven-day prospective forecast

The daily service issues one immutable 56-row point forecast for the next seven **complete New York local dates**. Horizon 1 is tomorrow; horizon 7 is seven dates after issue. It runs within 09:00–10:00 America/New_York. No validated prediction intervals exist. The service never promotes a historical simulation or rehearsal.

## Deployment prerequisites

Use a dedicated persistent host with the complete private source archive, Python environment, Git credentials limited to the `forecast-data` branch, and a backup destination outside the project workspace. Run the service under a dedicated local account. Configure `HOLIDAYPULSE_ALERT_WEBHOOK` on the host and as a GitHub Actions secret. The webhook receives failure metadata, never source bytes or forecast records. The host clock must be synchronized; check free disk space and the backup mount before enabling its scheduler.

Deploy the source code to `main`. For a manual release, create `forecast-data` with only `prospective_latest.json` and its immutable `issues/<id>.json`; keep it separate from private `data/prospective/`. Dispatch `Dashboard Pages` from `main`: it validates the branch snapshot and overlays only the checked public JSON. Protect both branches and configure Pages to deploy from GitHub Actions. For future automatic publication, copy `.github/workflows/prospective-pages.yml` to `forecast-data` and keep it updated there; GitHub runs a push workflow from the pushed branch.

## Current manual release

The December 2, 2026 manual issue is `issue-d5d23c554b16474a8a8835d34496bfa1`, issued at 12:55 PM New York time for December 3–9. Its local SQLite ledger and issued package are private and ignored by Git. The exporter writes only the checked 56-row public JSON pair to `data/prospective/v1/public_preview/`. The `forecast-data` branch carries that pair; the app source branch keeps a `NO_ISSUE` placeholder so a plain source build cannot impersonate an issued forecast. This is a one-time snapshot. The scheduled service and push-triggered Pages workflow are not activated.

Before activating automation, review `config/prospective_service_policy_v1.json` and `config/prospective_issuance_policy_v1.json`. From the owner account, calculate the **exact SHA-256** of the service policy and run:

```text
python src/issue_prospective_forecast.py approve-service <service-policy-sha256> <service-account-name>
```

This creates `data/prospective/v1/service_authorization.json` once. Copy it securely to the persistent host if approval was performed elsewhere. A changed service, issuer, or model policy invalidates this grant; obtain a new owner approval after review. The grant is a local-account control, not independent identity attestation. Its authorized window ends December 31, 2027; renew it deliberately before then.

## Daily schedule and command

Schedule the dedicated host to start at **08:00 New York time**, once per local date. The runner captures sources, builds a new validated target vintage when manifests change, fits a new model when needed, completes a 56-row real-clock rehearsal, waits until 09:00, and issues only if every check passes before 10:00. It backs up the ledger, issued package, and authorization records before exporting the public snapshot. Git pushes `forecast-data`; GitHub Actions validates and deploys Pages.

```text
python src/run_daily_prospective.py --output <private-staging-public-dir> --backup-root <off-host-mounted-backup-dir> --remote <authenticated-repository-url>
```

The output directory is staging only. `src/publish_prospective_data.py` commits the verified `prospective_latest.json` and immutable `issues/<id>.json` to `forecast-data`. Give the service Git credentials that cannot write application source branches. Keep the backup destination mounted and writable. Back up the source archive and model directory separately; the daily issuance backup covers the ledger, authorization, and issued package.

For the first run, keep the scheduler disabled and inspect `python src/issue_prospective_forecast.py rehearse` at the real clock, including all 56 row preflights and freshness. Activate the schedule only after that check and the owner grant. Never run `issue-service` manually to bypass a failed daily run. The existing `prepare-authorization` / `approve-authorization` / `issue` commands remain available for an exceptional exact-hash manual issue.

## Failure and release checks

Any capture, quality, fit, rehearsal, authorization, issue, backup, export, or push failure exits nonzero and sends a webhook alert. The Pages workflow sends its own alert if build or deployment fails. The prior committed package and public snapshot stay intact. The dashboard marks an older issue as overdue and hides past target dates; when all dates expire it shows no future values. Do not replace missing observations with zero.

If issuance committed but backup or publication failed, repair the failed dependency, verify the package, then use the same command with `--resume-latest`. This backs up and publishes the existing immutable issue; it does not issue a second forecast or change its timestamp.

After first publication, compare the ledger row, package manifest hash, public `issuance_id`, 56 values, and rendered dates. Repeat the check on the next day and inspect the expired-date behavior after an intentionally failed **isolated test** cycle. Future observed outcomes must join separately after quality validation; historical WAPE is not prospective accuracy.

## Cross-year source support

The forecast target-date limit has been removed. Annual source namespaces now continue from 2027, with separate captured manifests and quality-gated annual target builds joined into a current training vintage. New 2027 source schemas and the first cross-year target build still require a live source review once those files exist. Until that evidence passes, coverage and freshness checks fail closed rather than silently claiming current demand.
