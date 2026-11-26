# Forecast origin and availability protocol

## Issue convention

An issue date `T` means a forecast issued at **00:00 America/New_York at the start of T**. Horizon 1 targets T, horizon 2 targets T+1, and horizon 7 targets T+6. Current-day demand is not yet observed. The final full seven-day issue date is 2025-12-25, targeting through 2025-12-31. There are 1,455 daily full-horizon origins. `forecast_origin` and `issue_date` are naive *local dates* for calendar arithmetic; `issue_timestamp_ny` is an ISO-like local timestamp with the correct UTC offset. Daylight-saving changes can make adjacent midnights 23 or 25 elapsed hours apart. Horizon counts civil dates, not 24-hour intervals. TLC source timestamps remain interpreted as reported New York wall-clock values under the Phase 2 caveat.

The Phase 2 document described a T+1 through T+7 issue-at-end-of-day example. This Phase 4 implementation fixes the equivalent **beginning-of-day T through T+6** convention. A model using these tables must use the stored origin/horizon/target key and not shift dates again.

## Protocol A: `recent_data`

This is a hypothetical timely demand feed. A complete daily observation from service date D is available at midnight D+1. At issue T, the latest eligible date is usually T−1. The 2022-01-01 TLC drop-off keys are partial and never eligible as history, so those series initially have no history. This protocol does **not** describe actual historical TLC Open Data or verified MTA publication timing.

## Protocol B: `publication_aware`

For TLC, the availability date of every required source partition is its named month end plus **150 calendar days**, as specified in Phase 2. A daily target can enter a historical predictor only after *all* `required_source_partitions` have reached their assumed availability dates and its coverage is complete. The latest available month and date are calculated per origin and series. This is an assumed release policy; historical first-publication vintages were not recovered. The target label may be retained for later offline evaluation even when unpublished at the issue date; it is never copied into a predictor.

`latest_source_month_available` and `assumed_source_release_date` expose the TLC month boundary in Protocol B. They are audit metadata rather than predictors. They are null for Protocol A and MTA because those policies are daily-observation rules.

For MTA, the separate scenario policy makes a daily aggregate available **28 calendar days after its service date**. This is configurable in `config/feature_availability_policy.json` and is **not** a verified historical release schedule. It was chosen to keep recent MTA observations out of this operational simulation while retaining older observations. It is independent of the TLC month rule. A future operational claim requires actual MTA first-seen vintages or a verified release log.

## History and fitting cutoff

Each origin/series/protocol has one `last_observation_available_date` and one immutable history snapshot shared by all seven horizons. History features may depend on the target's *known* weekday or holiday position but draw values only from the origin's eligible records. No intermediate forecast-day actual can become a predictor for a later horizon. Partial TLC keys are labels with `label_eligible=false` and remain excluded from history.

`target_split` follows the target date: train 2022–2023, validation 2024, test 2025. `model_fitting_cutoff_date` is the minimum of last available observation and the split's permissible fit boundary: 2023-12-31 for validation, 2024-12-31 for test, and 2023-12-31 for training. This field is metadata for later model assembly; **no model was fitted**. Origins near split boundaries legitimately create rows in more than one target split. Those rows are not duplicate targets; each has a different origin/horizon. Later evaluation must specify whether to use one horizon per target or score origin/horizon combinations.

Missing history remains null. The status columns distinguish calendar-only rows from rows with at least one eligible observation. A seven-day or 28-day rolling statistic additionally requires all consecutive calendar dates in that window. No unavailable observation is forward-filled, and no historical value is imputed as zero. External actuals are absent.
