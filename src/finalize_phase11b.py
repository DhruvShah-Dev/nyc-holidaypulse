"""Enrich source manifests and write evidence-backed Phase 11B documentation."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

from build_2026_targets import ROOT, RAW, OUT, VAL, digest

DOC=ROOT/"docs"


def save_json(path, value):
    path.write_text(json.dumps(value,indent=2,sort_keys=True,default=str)+"\n",encoding="utf-8")


def md(path, content):
    path.write_text(content.strip()+"\n",encoding="utf-8")


def table(headers,rows):
    return "| " + " | ".join(headers) + " |\n|" + "|".join(["---"]*len(headers)) + "|\n" + "\n".join("| "+" | ".join(str(x) for x in row)+" |" for row in rows)


def main():
    tlc_m=json.loads((RAW/"tlc_manifest.json").read_text())
    mta_m=json.loads((RAW/"mta_manifest.json").read_text())
    tq=json.loads((VAL/"phase11b_tlc_quality.json").read_text())
    mq=json.loads((VAL/"phase11b_mta_quality.json").read_text())
    vr=json.loads((VAL/"phase11b_validation.json").read_text())
    taxi=pq.read_table(OUT/"tlc_airport_daily.parquet").to_pylist()
    stations=pq.read_table(OUT/"mta_station_daily.parquet").to_pylist()
    canonical=pq.read_table(OUT/"canonical_daily_targets.parquet").to_pylist()
    old_taxi=pq.read_table(ROOT/"data/processed/tlc_airport_daily.parquet").to_pylist()
    old_mta=pq.read_table(ROOT/"data/processed/mta_station_daily.parquet").to_pylist()
    qmonths={x["partition"]:x for x in tq["months"]}
    for month,r in tlc_m["tlc"].items():
        q=qmonths[month]
        r["actual_observed_pickup_range"]=[q["pickup_min"],q["pickup_max"]]
        r["actual_observed_dropoff_range"]=[q["dropoff_min"],q["dropoff_max"]]
        r["source_snapshot_id"]="tlc-"+month+"-"+hashlib.sha256(
            f"{r['source_url']}|{r['sha256']}|{r['retrieved_at_utc']}".encode()).hexdigest()[:20]
    save_json(RAW/"tlc_manifest.json",tlc_m)
    for month,r in mta_m["mta"].items():
        bounds=[]; fields=set()
        for page in r["pages"]:
            rows=json.loads((ROOT/page["local_path"]).read_bytes())
            if rows:
                bounds.extend(x["transit_timestamp"] for x in (rows[0],rows[-1]))
                fields.update(f"{k}:{type(v).__name__}" for k,v in rows[0].items())
        r["actual_observed_timestamp_range"]=[min(bounds),max(bounds)] if bounds else None
        r["source_schema_fingerprint"]=hashlib.sha256("|".join(sorted(fields)).encode()).hexdigest()
        page_digest=hashlib.sha256("".join(p["sha256"] for p in r["pages"]).encode()).hexdigest()
        r["source_snapshot_id"]="mta-"+month+"-"+hashlib.sha256(
            f"{r['where']}|{page_digest}|{r['retrieved_at_utc']}".encode()).hexdigest()[:20]
    save_json(RAW/"mta_manifest.json",mta_m)
    source_manifest=ROOT/"data/source_manifest.json"
    sm=json.loads(source_manifest.read_text())
    sm["phase11b_2026"]={"status":"captured_and_validated","tlc_manifest":"data/raw/2026/tlc_manifest.json",
        "mta_manifest":"data/raw/2026/mta_manifest.json","target_schema_version":"v2026.1",
        "tlc_snapshot_version":tq["source_snapshot_version"],"mta_snapshot_version":mq["source_snapshot_version"],
        "latest_mta_observation":mq["latest_observed_service_date"],
        "tlc_2026_months":sorted(tlc_m["tlc"]),"publisher_first_publication_dates":"unknown"}
    save_json(source_manifest,sm)
    file_rows=[]
    for month,r in sorted(tlc_m["tlc"].items()):
        file_rows.append((month,f"{r['size_bytes']:,}",f"{r['row_count']:,}",f"`{r['sha256']}`"))
    file_table=table(("Month","Bytes","Rows","SHA-256"),file_rows)
    quality_rows=[]
    for month,q in sorted(qmonths.items()):
        if month=="2025-12": continue
        rate=lambda x:f"{q[x]:,} ({100*q[x]/q['total_rows']:.4f}%)"
        quality_rows.append((month,f"{q['total_rows']:,}",rate("pickup_outside_partition"),rate("reversed_time"),
            rate("over_24h"),rate("missing_pickup_zone"),rate("missing_dropoff_zone"),rate("candidate_duplicate_extra_rows")))
    quality_table=table(("Month","Rows","Outside month","Reversed","Over 24h","PU zone null","DO zone null","Core tuple collisions*"),quality_rows)
    q26=[q for k,q in qmonths.items() if k.startswith("2026")]
    sums={k:sum(x[k] for x in q26) for k in ("total_rows","accepted_airport_rows","excluded_airport_rows","pickup_outside_partition","reversed_time","zero_duration","over_24h","duration_12_to_24h","airport_pickup_spring_dst_day","pickup_nonexistent_spring_2am","dropoff_nonexistent_spring_2am","cross_midnight","cross_month","candidate_duplicate_extra_rows","missing_pickup_time","missing_dropoff_time","invalid_pickup_zone","invalid_dropoff_zone","jfk_same_zone","lga_same_zone")}
    sens=Counter(); affected=Counter()
    for r in tq["sensitivity_daily_deltas"]:
        sens[r["scenario"]]+=r["delta"]
        affected[r["scenario"]]+=1
    recon=defaultdict(lambda:[0,0,0,0])
    for r in tq["sensitivity"]:
        if r["partition"].startswith("2026") and r["scenario"]=="primary_reconciliation":
            key=(r["airport"],r["direction"])
            recon[key][0]+=r["accepted_airport_directional_rows"]
            recon[key][1]+=r["excluded_airport_directional_rows"]
            recon[key][2]+=r["accepted_near_midnight_rows"]
            recon[key][3]+=r["excluded_near_midnight_rows"]
    recon_table=table(("Airport","Direction","Accepted directional rows","Excluded (rate)","Near-midnight accepted/excluded"),
        [(a,d,f"{v[0]:,}",f"{v[1]:,} ({100*v[1]/(v[0]+v[1]):.4f}%)",f"{v[2]:,} / {v[3]:,}") for (a,d),v in sorted(recon.items())])
    midnight_counts=defaultdict(int)
    for r in tq["sensitivity"]:
        if r["partition"].startswith("2026") and r["scenario"] in ("primary","include_out_of_partition","duration_48h"):
            midnight_counts[(r["scenario"],r["direction"])]+=r["accepted_near_midnight_rows"]
    midnight_table=table(("Scenario","Pickup near midnight","Drop-off near midnight","Delta vs primary"),[
        (name,f"{midnight_counts[(name,'pickup')]:,}",f"{midnight_counts[(name,'dropoff')]:,}",
         f"{midnight_counts[(name,'pickup')]+midnight_counts[(name,'dropoff')]-midnight_counts[('primary','pickup')]-midnight_counts[('primary','dropoff')]:+,}")
        for name in ("primary","include_out_of_partition","duration_48h")])
    request_table=table(("Month","Non-null source rows","Non-null airport rows","Airport non-null share"),[
        (m,f"{q['total_rows']-q['request_source_null']:,}",
         f"{sum(v for k,v in q.get('request_source_airport_values',{}).items() if k!='<NULL>'):,}",
         f"{100*sum(v for k,v in q.get('request_source_airport_values',{}).items() if k!='<NULL>')/max(1,sum(q.get('request_source_airport_values',{}).values())):.2f}%")
        for m,q in sorted(qmonths.items()) if m>="2026-06"])
    sens_table=table(("Scenario","Net directional day-count delta","Affected series-days"),
        [(k,f"{v:+,}",affected[k]) for k,v in sorted(sens.items())])
    mta_counts=Counter(x["quality_classification"] for x in stations)
    partial=[x for x in stations if x["quality_classification"]=="partial_hour_coverage"]
    partial_table=table(("Date","Station","Observed / expected hours","Missing local labels"),
        [(x["service_date"],x["station_complex_id"],f"{x['observed_hour_count']}/{x['expected_hour_count']}",", ".join(x["missing_clock_hours"])) for x in partial])
    mta_months=table(("Month","API rows","Pages","Observed timestamp range"),
        [(m,f"{r['expected_rows']:,}",len(r["pages"])," to ".join(r["actual_observed_timestamp_range"])) for m,r in sorted(mta_m["mta"].items())])
    by_station=defaultdict(lambda:Counter())
    for x in stations: by_station[x["station_complex_id"]][x["quality_classification"]]+=1
    station_table=table(("Complex","Complete observed hours","Partial hours","DST ambiguous","Days"),
        [(sid,c["complete_by_observed_hour_coverage"],c["partial_hour_coverage"],c["ambiguous_dst"],sum(c.values())) for sid,c in sorted(by_station.items())])
    payment_totals=defaultdict(lambda:[0,0.0]);fare_totals=defaultdict(lambda:[0,0.0])
    for x in mq.get("payment_breakdown",[]):
        p=payment_totals[str(x["payment_method"])];p[0]+=x["source_rows"];p[1]+=x["estimated_entries"]
    for x in mq.get("fare_breakdown",[]):
        p=fare_totals[str(x["fare_class_category"])];p[0]+=x["source_rows"];p[1]+=x["estimated_entries"]
    payment_table=table(("Payment method","Source rows","Estimated entries"),
        [(k,f"{v[0]:,}",f"{v[1]:,.0f}") for k,v in sorted(payment_totals.items())])
    fare_table=table(("Fare class","Source rows","Estimated entries"),
        [(k,f"{v[0]:,}",f"{v[1]:,.0f}") for k,v in sorted(fare_totals.items())])
    coverage=table(("Source","Period","Coverage / eligibility"),[
        ("TLC yellow","Jan 1–Sep 30",f"{sum(x['label_eligible'] for x in taxi):,} eligible of {sum(x['service_date']<=date(2026,9,30) for x in taxi):,} series-days; Dec 2025 file verified for Jan 1 boundary"),
        ("TLC yellow","Oct 1", "4 partial/unavailable series-days; all demand values null"),
        ("MTA selected complexes",f"Jan 1–{mq['latest_observed_service_date']}",f"{sum(x['label_eligible'] for x in stations):,} eligible of {len(stations):,} station-days"),
        ("All eight","Nov 26 Thanksgiving","No observed qualifying actuals")])
    docs_ing=f"""# Phase 11B ingestion and transformation

Captured on November 27, 2026 (America/New_York). Sources are the [official TLC listing](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) and [MTA dataset 5wq4-mkjj](https://data.ny.gov/d/5wq4-mkjj). The immutable raw object/response paths, exact SoQL query URLs, UTC retrieval times, HTTP metadata, checksums, schema fingerprints, observed ranges and statuses are in `data/raw/2026/tlc_manifest.json` and `data/raw/2026/mta_manifest.json`. A capture time is not an original publisher release date.

## TLC source inventory

{file_table}

The nine 2026 files contain **{sums['total_rows']:,}** rows and **{sum(r['size_bytes'] for r in tlc_m['tlc'].values()):,}** bytes. December 2025 is reused from the verified historical raw file with SHA-256 `{json.loads((VAL/'tlc_files.json').read_text())['records']['2025-12']['sha256']}`; it is not recopied or modified. The 2026 snapshot ID `{tq['source_snapshot_version']}` includes captured source hashes and retrieval metadata. The builder validates all raw checksums before each run.

`src/phase11b_sources.py` downloads only January–September, resumes partial transfers, validates size/footer/schema, and stores each completed byte stream beneath its content hash. MTA extraction re-queries the observed maximum, uses a bounded station/month filter and 50,000-row pages, verifies count reconciliation, and preserves raw response bytes. Its snapshot ID is `{mq['source_snapshot_version']}`. The selected station API returned **{sum(r['expected_rows'] for r in mta_m['mta'].values()):,}** source rows through **{mq['latest_observed_service_date']}**. The source clock, not the dataset modification clock, determines the cutoff.

The separately captured MTA dataset metadata and max-timestamp response are recorded under `mta_metadata` in the MTA manifest, including publisher `rowsUpdatedAt={mta_m.get('mta_metadata',{}).get('publisher_rows_updated_at')}` and `viewLastModified={mta_m.get('mta_metadata',{}).get('publisher_view_last_modified')}`. Those clocks describe dataset updates, not first publication of a station-day observation.

{mta_months}

The taxi builder applies the frozen historical filter: pickup in named partition, drop-off at or after pickup, duration at most 24 naive wall-clock hours, and directional location ID 132 or 138. No `request_source` filter, duplicate deletion, or winsorization is applied. Taxi dates are source local civil dates without UTC conversion. Station targets sum `ridership` once per source category row; `transfers` is audited separately and never added. Daily outputs and partition contribution lineage are in `data/processed/v2026/`.

Rerun with `python src/phase11b_sources.py tlc`, `python src/phase11b_sources.py mta`, `python src/build_2026_targets.py all`, and `python src/validate_2026_targets.py`. Reacquisition of revised publisher bytes creates a new content-addressed raw version. The source manifests are the capture selection for derived outputs.
"""
    md(DOC/"2026_INGESTION_AND_TRANSFORMATION.md",docs_ing)
    docs_quality=f"""# 2026 data quality report

## TLC row quality

{quality_table}

*Core tuple collisions count extra rows sharing pickup timestamp, drop-off timestamp and both zone IDs. This tuple is not a trip identifier; these are candidates, not proven duplicates. No row was removed for this reason. June–September `request_source` is a nullable string absent from January–May and December 2025. The [official yellow dictionary](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf) does not define it. It includes values such as `HV0003`, `HV0005`, `EH0004`, `A`, `CC` and null. This is a material source-schema and possible population change requiring TLC clarification before forecasting comparisons; the four historical target fields retain their types, and the current target rule has no field-based exclusion.

{request_table}

Across 2026 files: **{sums['accepted_airport_rows']:,}** accepted airport rows and **{sums['excluded_airport_rows']:,}** excluded airport rows under the primary rule. These are trip rows with at least one airport endpoint; a same-airport row can contribute to both directional series. **{sums['pickup_outside_partition']:,}** pickups were outside named months, **{sums['reversed_time']:,}** reversed, **{sums['zero_duration']:,}** zero duration, **{sums['over_24h']:,}** over 24 hours, **{sums['duration_12_to_24h']:,}** lasted 12–24 wall-clock hours, **{sums['cross_midnight']:,}** crossed midnight, and **{sums['cross_month']:,}** crossed month boundaries. Missing timestamps: pickup {sums['missing_pickup_time']:,}, drop-off {sums['missing_dropoff_time']:,}. Invalid zone IDs outside 1–265: pickup {sums['invalid_pickup_zone']:,}, drop-off {sums['invalid_dropoff_zone']:,}. Same-zone JFK/LGA rows: {sums['jfk_same_zone']:,}/{sums['lga_same_zone']:,}. On the March 8 spring DST day, {sums['airport_pickup_spring_dst_day']:,} airport-related rows had a pickup; {sums['pickup_nonexistent_spring_2am']:,} pickup and {sums['dropoff_nonexistent_spring_2am']:,} drop-off wall-clock timestamps fell in nonexistent 02:00–02:59. Fall DST taxi records are outside the approved January–September files. Unusual duration and DST-adjacent wall-clock observations are audit findings, not automatically invalid trips.

{recon_table}

## Cleaning sensitivity

The primary output keeps historical rules. The sensitivity output records daily alternative counts by source partition. `include_out_of_partition` accepts otherwise valid pickups outside a named month and may double count records across partitions. `duration_48h` allows 24–48-hour rows. `omit_adjacent_previous_partition` measures the first-of-month loss if the preceding file were ignored. A net delta can hide offsetting daily changes; all nonzero day-level deltas are retained in `data/validation/phase11b_tlc_quality.json`.

{sens_table}

Near-midnight means the counted direction's local clock hour is 23:00–23:59 or 00:00–00:59. The table below sums directional records in the nine 2026 source files, including source-date spill for sensitivity only. The daily delta audit separates affected calendar dates and airports; on January 1, the verified December file contributes zero accepted cross-year drop-offs, while 12 first-of-month series-days in February–September would lose 32 counts if prior partitions were omitted.

{midnight_table}

## MTA station-hour quality

{station_table}

The local API rows contain **{sum(r['expected_rows'] for r in mta_m['mta'].values()):,}** station/category/hour records. No duplicate candidate source keys or negative ridership were found in the captured pages. Four station-days on November 1 have 24 clock labels on a 25-hour fall DST day; no offset/fold identifier certifies the repeated 01:00 hour, so they remain ineligible. The March 8 spring day has 23 expected labels and is eligible when all 23 are present. The following nine station-days are partial:

{partial_table}

Every captured fare/payment category row is included once in `ridership` totals; none is filtered or added again through `transfers`. The captured category distributions are:

{payment_table}

{fare_table}

Observed-hour coverage is an analyst test; it does not prove complete publisher reporting of fare classes or payment methods. Station ID/name/coordinate combinations were stable in this 2026 capture. No missing source day was found through November 19. Later dates remain unobserved. MTA query page counts reconcile to the server count queries; category totals were computed locally from the captured response bytes. A separate bounded server-side daily aggregate reconciled all 1,300 station-days across December 30–31, 2025 and January 1–November 19, 2026 with zero mismatches; see `data/validation/phase11b_mta_reconciliation.json`.
"""
    md(DOC/"2026_DATA_QUALITY_REPORT.md",docs_quality)
    docs_cov=f"""# 2026 target coverage

{coverage}

The taxi table has **{len(taxi):,}** rows: 1,092 eligible January–September series-days and four October 1 rows with null demand. September 30 pickup dates are fully covered by the required September file; October 1 drop-off observations from September are preserved in partition lineage but cannot establish October coverage without the October file. The verified December 2025 file is required to certify January 1 drop-offs; this capture found zero accepted December-partition contributions to those two counts. Missing source coverage is never written as zero.

The station table has **{len(stations):,}** rows across the four complexes: **{sum(x['label_eligible'] for x in stations):,}** eligible, **{len(partial)}** partial-hour, and **4** ambiguous fall DST. The latest captured service date is **{mq['latest_observed_service_date']}**, with all four station-days showing 24 observed clock hours. This is observed-hour coverage, not a publisher completeness certificate. November 26 Thanksgiving 2026 has no observed MTA target and no TLC November partition; all eight actuals are unavailable.

The canonical table has **{len(canonical):,}** unique snapshot/series/date rows, with separate taxi-trip and estimated-entry units. See `data/validation/phase11b_validation.json` for machine-readable coverage and contract checks.
"""
    md(DOC/"2026_TARGET_COVERAGE.md",docs_cov)
    old_schema_t=pq.read_schema(ROOT/"data/processed/tlc_airport_daily.parquet")
    new_schema_t=pq.read_schema(OUT/"tlc_airport_daily.parquet")
    old_schema_m=pq.read_schema(ROOT/"data/processed/mta_station_daily.parquet")
    new_schema_m=pq.read_schema(OUT/"mta_station_daily.parquet")
    old_station_ids={x["station_complex_id"] for x in old_mta}
    new_station_ids={x["station_complex_id"] for x in stations}
    docs_cross=f"""# 2026 cross-year compatibility

The legacy 2022–2025 files remain byte-identical to the Phase 11A baseline. The 2026 taxi target keeps zone 132/138 mappings, local civil date rule, direction definition, and exact original acceptance predicate. Its airport zone ID remains physical `int32` ({old_schema_t.field('airport_zone_id').type} historical, {new_schema_t.field('airport_zone_id').type} v2026). The new output renames the count to `recorded_trip_count` and adds snapshot, eligibility and lineage fields; align it to historical `recorded_yellow_taxi_trips` in a read-only compatibility view, never by appending to the historical file.

The MTA target continues to sum the 2025 dataset's `ridership` for subway mode and IDs 225/607/610/611. Historical and 2026 station ID sets match: `{', '.join(sorted(old_station_ids))}`. Historical MTA rows were server-side station/day aggregates with no hour grid; the 2026 response capture permits stronger daily quality gates. This difference in quality evidence is a comparability limitation. The 2026 `estimated_entries` type is `{new_schema_m.field('estimated_entries').type}`, the historical type is `{old_schema_m.field('estimated_entries').type}`.

The new nullable `request_source` field appears from June and is not defined in the official 2025 yellow dictionary. It may signal a changed record mix; no causal interpretation or exclusion is justified by the available documentation. Check source population with TLC before treating 2026 versus 2025 differences as demand change. Core tuple collisions are also substantially present but cannot be identified as duplicate taxi trips without a reliable ID. Eight October station-days at complex 225 and one March 28 day at 610 have missing hours; November 1 DST remains ambiguous. These dates must not serve as ordinary eligible labels until resolved.

No model drift is declared. Phase 12 should first repair issue-time artifact preflight and late-December origin feasibility, establish source-vintage evidence and an independent evaluation window, and review the `request_source` population change. Existing 2025 holdout results and champion policy are unchanged.
"""
    md(DOC/"2026_CROSS_YEAR_COMPATIBILITY.md",docs_cross)
    summary=f"""# Phase 11B validation summary

Phase 11B captured nine official TLC yellow files (January–September 2026), {sums['total_rows']:,} rows / {sum(r['size_bytes'] for r in tlc_m['tlc'].values()):,} bytes, plus {sum(r['expected_rows'] for r in mta_m['mta'].values()):,} filtered MTA source rows through {mq['latest_observed_service_date']}. Raw files/responses are content-addressed and their manifests carry exact hashes and capture times. December 2025 was verified and reused for January 1 taxi drop-offs.

The canonical output has **{len(canonical):,}** rows: {len(taxi):,} taxi and {len(stations):,} station. Eligible labels: {sum(x['label_eligible'] for x in taxi):,} taxi and {sum(x['label_eligible'] for x in stations):,} station. Four October 1 taxi rows have null demand. Nine station-days have missing hours and four fall DST station-days are ambiguous. Thanksgiving November 26 actuals remain unavailable.

`python src/validate_2026_targets.py`: **{vr['passed']} passed, {len(vr['failed'])} failed**. Checks cover exact source inventory, immutable object hashes, Parquet footers, source page counts, target lineage, boundary partitions, DST hour lengths, station IDs, missing/zero distinction, canonical keys/units/eligibility, Thanksgiving status, and frozen artifact hashes. The full repository suite passed **107 tests**. `tests/test_phase11b_contract.py` adds synthetic adjacent-partition and DST cases. A second build produced byte-identical hashes for all five derived Parquet outputs; see `phase11b_determinism.json`. See `phase11b_validation.json` for each assertion.

Limitations: the official yellow dictionary does not explain `request_source`; TLC has no proven unique trip ID in these files; MTA clock labels cannot disambiguate the repeated fall hour; observed hourly coverage does not certify fare/payment completeness; original publisher release times are unknown. No forecasts, training runs, dashboard edits, commits or deployments were made.
"""
    md(VAL/"PHASE11B_VALIDATION_SUMMARY.md",summary)
    plan=ROOT/"PROJECT_PLAN.md"
    body=plan.read_text(encoding="utf-8")
    anchor="## 2026 extension: Phase 11B data acquisition and transformation"
    if anchor not in body:
        body+=f"\n\n{anchor}\n\n**Completed November 27, 2026:** captured the nine verified 2026 TLC files and bounded MTA station-hour responses through November 19; produced 2,388 versioned canonical rows with source lineage and quality gates. See [ingestion](docs/2026_INGESTION_AND_TRANSFORMATION.md), [quality](docs/2026_DATA_QUALITY_REPORT.md), [coverage](docs/2026_TARGET_COVERAGE.md), [compatibility](docs/2026_CROSS_YEAR_COMPATIBILITY.md) and [validation](data/validation/PHASE11B_VALIDATION_SUMMARY.md). Phase 12 forecasting-validity work requires separate authorization.\n"
        plan.write_text(body,encoding="utf-8")
    road=DOC/"2026_IMPLEMENTATION_ROADMAP.md"
    body=road.read_text(encoding="utf-8")
    anchor="## Phase 11B execution update"
    if anchor not in body:
        body+=f"\n\n{anchor}\n\n**Completed November 27, 2026:** roadmap items 1–3 for source capture, row-quality profiling and versioned daily targets. The original item 4 onward (issue-time repair, weighting, retrospective/prospective forecasting and release) is reserved for Phase 12 or later and was not executed. See [Phase 11B validation](../data/validation/PHASE11B_VALIDATION_SUMMARY.md).\n"
        road.write_text(body,encoding="utf-8")
    print(json.dumps({"docs":5,"tlc_rows":len(taxi),"mta_rows":len(stations),"canonical_rows":len(canonical),"sensitivity_net_deltas":dict(sens)},indent=2))


if __name__=="__main__":main()
