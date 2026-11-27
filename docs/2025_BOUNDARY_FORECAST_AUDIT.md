# Frozen 2025 boundary audit v1

The read-only `src/audit_phase12.py` regenerated `data/validation/phase12/2025_champion_issue_audit_v1.parquet` directly from selected champion test rows. It found **147** rows with a nominal model fit date after issue: 63 recent-data and 84 publication-aware, all station series, across origins December 26–31, 2024. Of these, **45** also have training cutoff after issue. No reference availability violation was found. There are **42** affected horizon-7 rows across both protocols: 18 recent-data and **24 publication-aware**. The latter is the Protocol B dashboard comparison cited in the case study. This reconciles the 24-row claim with the larger all-protocol count.

| Protocol / family | Rows | Proven timing defects | All-row WAPE | WAPE excluding proven defects |
|---|---:|---:|---:|---:|
| Recent-data / airport | 10,136 | 0 | 10.0103% | 10.0103% |
| Recent-data / station | 10,136 | 63 | 6.7143% | 6.6448% |
| Publication-aware / airport | 10,136 | 0 | 8.6444% | 8.6444% |
| Publication-aware / station | 10,136 | 84 | 6.4316% | 6.3487% |

These are all-horizon metrics; repeated target dates are correlated. No additional violation was provable from the stored date fields. Rows without a proven defect have incomplete artifact/source vintage provenance, so they are **not certified prospective forecasts**. The audit table marks these `provenance_unverified`. The original point predictions, champion policy and corrected intervals remain unchanged. Hashes and exact recomputation are in the Phase 12 evidence folder.
