# Phase 15A.1 validation summary

Scope: dashboard, derived reporting export, tests, screenshots and documentation. Frozen models, forecasts, policies, targets, source snapshots and issuance artifacts were not edited.

| Check | Result |
|---|---|
| Baseline before edits | 3 frontend unit tests, 12 browser tests and production build passed |
| Export reconciliation | Protocol A airport 15.25%, station 8.68%; Protocol B airport 18.82%, station 9.07% horizon-7 WAPE; 4,642 scored rows across four primary groups |
| Reporting tests | 2 passed: source hashes, row counts, exact benchmark keys and WAPE, period boundaries, no 2026 intervals |
| Frontend unit tests | 6 passed, including missing actuals, matched-date coverage and aggregate interval suppression |
| Browser tests | 9 passed across 1440px desktop, 820px tablet and 390px mobile; page title, 2025 detail views, all four contexts, filters, reset, keyboard, 2026 reconciliation, no page or console errors, and no horizontal page overflow |
| Final production build | Passed; main JS 681.51 kB raw / 195.76 kB gzip, simulation chunk 10.21 kB raw / 3.62 kB gzip, CSS 17.29 kB raw / 4.54 kB gzip |
| Updated screenshots | 24 captures: simulation, five 2025 detail views, historical demand and prospective empty state at desktop, tablet and mobile widths |
| Initial data transfer | 16,272,095 baseline bytes to 24,703 bytes in the new default simulation context; context change limits direct timing comparison |
| Frozen Phase 13 policy SHA-256 | `3b8074bfe12c8120806f0ece24e9bed765c02a831614c93bb886e145cc011ab2` |
| Frozen selected prediction SHA-256 | `a1c8c1ac2baf1c1b8d96974a7c104be5f5bc12cc6c6ec28c5cd147cbf8611403` |
| Frozen matched benchmark SHA-256 | `0ef50f87bfefcc58e89dc5947424565f9fd84da806c1e0780ef66a7121d0fb76` |

The local issuance check found an authorization request and non-issued rehearsals, but no `data/prospective/v1/issuance_ledger.sqlite3` or `issued` package directory. The dashboard therefore shows no genuine prospective forecast. This read-only check does not establish deployment or source freshness.
