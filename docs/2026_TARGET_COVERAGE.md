# 2026 target coverage

| Source | Period | Coverage / eligibility |
|---|---|---|
| TLC yellow | Jan 1–Sep 30 | 1,092 eligible of 1,092 series-days; Dec 2025 file verified for Jan 1 boundary |
| TLC yellow | Oct 1 | 4 partial/unavailable series-days; all demand values null |
| MTA selected complexes | Jan 1–2026-11-19 | 1,279 eligible of 1,292 station-days |
| All eight | Nov 26 Thanksgiving | No observed qualifying actuals |

The taxi table has **1,096** rows: 1,092 eligible January–September series-days and four October 1 rows with null demand. September 30 pickup dates are fully covered by the required September file; October 1 drop-off observations from September are preserved in partition lineage but cannot establish October coverage without the October file. The verified December 2025 file is required to certify January 1 drop-offs; this capture found zero accepted December-partition contributions to those two counts. Missing source coverage is never written as zero.

The station table has **1,292** rows across the four complexes: **1,279** eligible, **9** partial-hour, and **4** ambiguous fall DST. The latest captured service date is **2026-11-19**, with all four station-days showing 24 observed clock hours. This is observed-hour coverage, not a publisher completeness certificate. November 26 Thanksgiving 2026 has no observed MTA target and no TLC November partition; all eight actuals are unavailable.

The canonical table has **2,388** unique snapshot/series/date rows, with separate taxi-trip and estimated-entry units. See `data/validation/phase11b_validation.json` for machine-readable coverage and contract checks.
