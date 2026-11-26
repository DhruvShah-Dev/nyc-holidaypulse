# Target definitions

## Primary: yellow taxi airport trips

For each valid yellow record, use `tpep_pickup_datetime` and `PULocationID` for a pickup series; use `tpep_dropoff_datetime` and `DOLocationID` for a drop-off series. Map official Taxi Zone Lookup IDs 132 = JFK Airport and 138 = LaGuardia Airport. Treat the reported, timezone-naive timestamps as **New York local wall-clock values** for date extraction; the inspected TLC dictionary does not explicitly confirm timezone, so this remains a documented assumption. A record counts once per matching directional series. Separate pickup and drop-off counts; never add them as unique trips. The Phase 2 preliminary rule requires pickup within the named source month, drop-off no earlier than pickup, and duration at most 24 hours; see [TLC schema audit](TLC_SCHEMA_AUDIT.md). Do not use `RatecodeID` or `airport_fee` as the airport classifier: they encode fare/fee policy, not both endpoints.

```sql
-- Simplified illustration only. The executed Phase 2 builder also applies
-- source-month and timestamp validity rules and retains partition lineage.
SELECT CAST(tpep_pickup_datetime AS DATE) AS service_date,
       PULocationID AS airport_zone_id, COUNT(*) AS yellow_pickups
FROM yellow_trips
WHERE PULocationID IN (132, 138)
GROUP BY 1, 2;
```

Four series are JFK pickups/drop-offs and LaGuardia pickups/drop-offs. Trips are observed licensed yellow taxi activity, not passenger or airport arrival counts.

## Service-category expansion

Green uses `lpep_pickup_datetime`, `lpep_dropoff_datetime`, and `PULocationID`/`DOLocationID`; HVFHV uses `pickup_datetime`, `dropoff_datetime`, and `PULocationID`/`DOLocationID`. The standard FHV dictionary lists both location IDs in its current version but historical drop-off completeness and category comparability remain unverified. TLC says HVFHV is separate from general FHV since 2019; use disjoint monthly files and inspect base/category boundaries before any addition. An all-service total is **not approved by this audit**.

## Secondary: MTA station entries

Filter `transit_mode='subway'` and an empirically stable `station_complex_id`; aggregate `SUM(ridership)` by local `DATE(transit_timestamp)`. The row grain includes hour, station complex, mode, payment method, and fare class. `transfers` is included in `ridership`. Require one stable ID-to-name/coordinates mapping or documented changes, no double aggregation across duplicates, and daily coverage checks. The metric is estimated station entries, not visits to a nearby attraction.

## Derived peak flag

Define a series-specific threshold from training data only, e.g. the 90th percentile of comparable calendar days. A predicted exceedance is a review signal, not evidence of capacity shortage.
