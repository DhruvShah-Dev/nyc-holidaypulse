# 2026 data quality report

## TLC row quality

| Month | Rows | Outside month | Reversed | Over 24h | PU zone null | DO zone null | Core tuple collisions* |
|---|---|---|---|---|---|---|---|
| 2026-01 | 3,724,889 | 7 (0.0002%) | 1 (0.0000%) | 35 (0.0009%) | 0 (0.0000%) | 0 (0.0000%) | 8,974 (0.2409%) |
| 2026-02 | 3,399,866 | 16 (0.0005%) | 2 (0.0001%) | 37 (0.0011%) | 0 (0.0000%) | 0 (0.0000%) | 5,383 (0.1583%) |
| 2026-03 | 3,952,451 | 19 (0.0005%) | 2 (0.0001%) | 28 (0.0007%) | 0 (0.0000%) | 0 (0.0000%) | 3,638 (0.0920%) |
| 2026-04 | 3,831,240 | 12 (0.0003%) | 0 (0.0000%) | 21 (0.0005%) | 0 (0.0000%) | 0 (0.0000%) | 2,350 (0.0613%) |
| 2026-05 | 4,090,836 | 14 (0.0003%) | 0 (0.0000%) | 32 (0.0008%) | 0 (0.0000%) | 0 (0.0000%) | 2,354 (0.0575%) |
| 2026-06 | 3,837,248 | 17 (0.0004%) | 1 (0.0000%) | 31 (0.0008%) | 0 (0.0000%) | 0 (0.0000%) | 2,235 (0.0582%) |
| 2026-07 | 3,530,109 | 46 (0.0013%) | 1 (0.0000%) | 37 (0.0010%) | 0 (0.0000%) | 0 (0.0000%) | 3,651 (0.1034%) |
| 2026-08 | 3,336,716 | 15 (0.0004%) | 3 (0.0001%) | 42 (0.0013%) | 0 (0.0000%) | 0 (0.0000%) | 4,264 (0.1278%) |
| 2026-09 | 3,876,044 | 22 (0.0006%) | 0 (0.0000%) | 18 (0.0005%) | 0 (0.0000%) | 0 (0.0000%) | 4,181 (0.1079%) |

*Core tuple collisions count extra rows sharing pickup timestamp, drop-off timestamp and both zone IDs. This tuple is not a trip identifier; these are candidates, not proven duplicates. No row was removed for this reason. June–September `request_source` is a nullable string absent from January–May and December 2025. The [official yellow dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf) does not define it. It includes values such as `HV0003`, `HV0005`, `EH0004`, `A`, `CC` and null. This is a material source-schema and possible population change requiring TLC clarification before forecasting comparisons; the four historical target fields retain their types, and the current target rule has no field-based exclusion.

| Month | Non-null source rows | Non-null airport rows | Airport non-null share |
|---|---|---|---|
| 2026-06 | 1,013,180 | 9,317 | 3.02% |
| 2026-07 | 969,417 | 11,880 | 4.01% |
| 2026-08 | 920,849 | 14,286 | 4.82% |
| 2026-09 | 1,190,092 | 18,820 | 5.97% |

Across 2026 files: **2,666,102** accepted airport rows and **119** excluded airport rows under the primary rule. These are trip rows with at least one airport endpoint; a same-airport row can contribute to both directional series. **168** pickups were outside named months, **10** reversed, **419,875** zero duration, **281** over 24 hours, **5,997** lasted 12–24 wall-clock hours, **372,694** crossed midnight, and **13,062** crossed month boundaries. Missing timestamps: pickup 0, drop-off 0. Invalid zone IDs outside 1–265: pickup 0, drop-off 0. Same-zone JFK/LGA rows: 63,066/16,264. On the March 8 spring DST day, 12,159 airport-related rows had a pickup; 0 pickup and 2 drop-off wall-clock timestamps fell in nonexistent 02:00–02:59. Fall DST taxi records are outside the approved January–September files. Unusual duration and DST-adjacent wall-clock observations are audit findings, not automatically invalid trips.

| Airport | Direction | Accepted directional rows | Excluded (rate) | Near-midnight accepted/excluded |
|---|---|---|---|---|
| jfk | dropoff | 286,308 | 26 (0.0091%) | 6,531 / 0 |
| jfk | pickup | 1,333,141 | 83 (0.0062%) | 140,515 / 17 |
| lga | dropoff | 311,166 | 11 (0.0035%) | 1,970 / 0 |
| lga | pickup | 840,567 | 17 (0.0020%) | 85,023 / 6 |

## Cleaning sensitivity

The primary output keeps historical rules. The sensitivity output records daily alternative counts by source partition. `include_out_of_partition` accepts otherwise valid pickups outside a named month and may double count records across partitions. `duration_48h` allows 24–48-hour rows. `omit_adjacent_previous_partition` measures the first-of-month loss if the preceding file were ignored. A net delta can hide offsetting daily changes; all nonzero day-level deltas are retained in `data/validation/phase11b_tlc_quality.json`.

| Scenario | Net directional day-count delta | Affected series-days |
|---|---|---|
| duration_48h | +82 | 69 |
| include_out_of_partition | +15 | 13 |
| omit_adjacent_previous_partition | -32 | 12 |

Near-midnight means the counted direction's local clock hour is 23:00–23:59 or 00:00–00:59. The table below sums directional records in the nine 2026 source files, including source-date spill for sensitivity only. The daily delta audit separates affected calendar dates and airports; on January 1, the verified December file contributes zero accepted cross-year drop-offs, while 12 first-of-month series-days in February–September would lose 32 counts if prior partitions were omitted.

| Scenario | Pickup near midnight | Drop-off near midnight | Delta vs primary |
|---|---|---|---|
| primary | 225,538 | 8,501 | +0 |
| include_out_of_partition | 225,550 | 8,501 | +12 |
| duration_48h | 225,546 | 8,501 | +8 |

## MTA station-hour quality

| Complex | Complete observed hours | Partial hours | DST ambiguous | Days |
|---|---|---|---|---|
| 225 | 314 | 8 | 1 | 323 |
| 607 | 322 | 0 | 1 | 323 |
| 610 | 321 | 1 | 1 | 323 |
| 611 | 322 | 0 | 1 | 323 |

The local API rows contain **230,216** station/category/hour records. No duplicate candidate source keys or negative ridership were found in the captured pages. Four station-days on November 1 have 24 clock labels on a 25-hour fall DST day; no offset/fold identifier certifies the repeated 01:00 hour, so they remain ineligible. The March 8 spring day has 23 expected labels and is eligible when all 23 are present. The following nine station-days are partial:

| Date | Station | Observed / expected hours | Missing local labels |
|---|---|---|---|
| 2026-03-28 | 610 | 23/24 | 03 |
| 2026-10-20 | 225 | 23/24 | 02 |
| 2026-10-21 | 225 | 21/24 | 02, 03, 23 |
| 2026-10-22 | 225 | 22/24 | 02, 23 |
| 2026-10-23 | 225 | 22/24 | 01, 02 |
| 2026-10-27 | 225 | 23/24 | 03 |
| 2026-10-28 | 225 | 22/24 | 02, 03 |
| 2026-10-29 | 225 | 21/24 | 01, 02, 23 |
| 2026-10-30 | 225 | 23/24 | 02 |

Every captured fare/payment category row is included once in `ridership` totals; none is filtered or added again through `transfers`. The captured category distributions are:

| Payment method | Source rows | Estimated entries |
|---|---|---|
| metrocard | 77,115 | 786,608 |
| omny | 153,101 | 112,731,390 |

| Fare class | Source rows | Estimated entries |
|---|---|---|
| Metrocard - Fair Fare | 226 | 250 |
| Metrocard - Full Fare | 12,514 | 49,598 |
| Metrocard - Other | 29,535 | 571,200 |
| Metrocard - Seniors & Disability | 8,201 | 15,199 |
| Metrocard - Unlimited 30-Day | 16,325 | 106,966 |
| Metrocard - Unlimited 7-Day | 10,314 | 43,395 |
| OMNY - Fair Fare | 30,785 | 2,748,060 |
| OMNY - Full Fare | 30,958 | 100,315,996 |
| OMNY - Other | 30,653 | 2,058,140 |
| OMNY - Seniors & Disability | 30,442 | 5,020,760 |
| OMNY - Students | 30,263 | 2,588,434 |

Observed-hour coverage is an analyst test; it does not prove complete publisher reporting of fare classes or payment methods. Station ID/name/coordinate combinations were stable in this 2026 capture. No missing source day was found through November 19. Later dates remain unobserved. MTA query page counts reconcile to the server count queries; category totals were computed locally from the captured response bytes. A separate bounded server-side daily aggregate reconciled all 1,300 station-days across December 30–31, 2025 and January 1–November 19, 2026 with zero mismatches; see `data/validation/phase11b_mta_reconciliation.json`.
