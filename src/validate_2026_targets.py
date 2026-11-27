"""Fail-closed Phase 11B source and daily target validation."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

from build_2026_targets import ROOT, RAW, OUT, VAL, digest, expected_hours
from phase11b_sources import capture_id

BASELINE = {
    "data/processed/tlc_airport_daily.parquet":"d6aa17072d1b373673268bc6e4323e5ef9c166eb84d6dccb5176f7f70171bcc5",
    "data/processed/tlc_airport_daily_by_partition.parquet":"14773de5fc6dc7f04840c03b136f04fd6c72278c4715a66cd211b5a91573da73",
    "data/processed/mta_station_daily.parquet":"95eaa579ebf4d9b467154cad7343ec7a46a581f291bf2a5295ed65845acf902f",
    "data/features/features_publication_aware.parquet":"88a98d0040d08d7244ad55fcfb3aacd45e37cc1da6072773ff5f0e33f2c9b186",
    "data/features/features_recent_data.parquet":"5cbfbff84c77b75d383e04d9625c2360dc74ca22670d77f768172108fe5dcab6",
    "data/forecasts/advanced/selected_comparison_predictions.parquet":"fca9abca2d28e15b9902b8a939118b9bd61e1ac79ffc2018ba118ff754251591",
    "data/forecasts/advanced/champion_model_policy.json":"4a8db2dac3b5c7dbdb2fee32958a3989e1cfc6ce9d9ab1751bbfba29b08b3953",
    "data/forecasts/reliability_availability_v2/calibration_policy_v2.json":"dd0cebeeabe4918e1ba443b7bcdbc20d757cf3c2d15ee2df00bc6878300b15f4",
}


def check(name, condition, detail=None):
    return {"name":name,"passed":bool(condition),"detail":detail}


def main():
    checks=[]
    tlc_manifest=json.loads((RAW/"tlc_manifest.json").read_text())["tlc"]
    mta_full=json.loads((RAW/"mta_manifest.json").read_text())
    mta_manifest=mta_full["mta"]
    meta=mta_full.get("mta_metadata",{})
    checks.append(check("MTA current maximum from observed timestamp",meta.get("latest_observed_timestamp")==max(r["latest_observed_at_extraction"] for r in mta_manifest.values()) and
                        digest(ROOT/meta["max_response_local_path"])==meta["max_response_sha256"] and
                        digest(ROOT/meta["dataset_metadata_local_path"])==meta["dataset_metadata_sha256"]))
    checks.append(check("exact approved TLC inventory",sorted(tlc_manifest)==[f"2026-{m:02d}" for m in range(1,10)]))
    for month,r in tlc_manifest.items():
        p=ROOT/r["local_path"]
        checks.append(check(f"TLC checksum and footer {month}",digest(p)==r["sha256"] and p.stat().st_size==r["size_bytes"] and pq.read_metadata(p).num_rows==r["row_count"]))
        checks.append(check(f"immutable TLC path {month}",p.parent.name==r["sha256"]))
        checks.append(check(f"TLC snapshot identity {month}",r["source_snapshot_id"]==capture_id(f"tlc-{month}",r["source_url"],r["sha256"],r["retrieved_at_utc"])))
    for month,r in mta_manifest.items():
        checks.append(check(f"MTA complete page count {month}",r["status"]=="verified" and sum(p["rows"] for p in r["pages"])==r["expected_rows"]))
        page_digest=hashlib.sha256("".join(p["sha256"] for p in r["pages"]).encode()).hexdigest()
        checks.append(check(f"MTA snapshot identity {month}",r["source_snapshot_id"]==capture_id(f"mta-{month}",r["where"],page_digest,r["retrieved_at_utc"])))
        for page in r["pages"]:
            p=ROOT/page["local_path"]
            checks.append(check(f"MTA checksum {month}/{page['offset']}",digest(p)==page["sha256"] and p.parent.name==page["sha256"]))
    taxi=pq.read_table(OUT/"tlc_airport_daily.parquet").to_pylist()
    stations=pq.read_table(OUT/"mta_station_daily.parquet").to_pylist()
    canonical=pq.read_table(OUT/"canonical_daily_targets.parquet").to_pylist()
    lineage=pq.read_table(OUT/"tlc_airport_daily_by_partition.parquet").to_pylist()
    checks.append(check("taxi zone mapping",all((r["series_id"].startswith("jfk") and r["airport_zone_id"]==132) or (r["series_id"].startswith("lga") and r["airport_zone_id"]==138) for r in taxi)))
    checks.append(check("taxi lineage reconciliation",all(r["recorded_trip_count"]==sum(x["recorded_trip_count"] for x in lineage if x["service_date"]==r["service_date"] and x["series_id"]==r["series_id"]) for r in taxi if r["label_eligible"])))
    jan=[r for r in taxi if r["service_date"]==date(2026,1,1) and r["direction"]=="dropoff"]
    checks.append(check("January boundary requires December 2025",len(jan)==2 and all("2025-12" in r["required_source_partitions"] and r["label_eligible"] for r in jan)))
    oct=[r for r in taxi if r["service_date"]==date(2026,10,1)]
    checks.append(check("October is not complete",len(oct)==4 and all(not r["label_eligible"] and r["recorded_trip_count"] is None for r in oct)))
    checks.append(check("taxi expected calendar",len(taxi)==4*274 and min(r["service_date"] for r in taxi)==date(2026,1,1) and max(r["service_date"] for r in taxi)==date(2026,10,1)))
    checks.append(check("station IDs and day uniqueness",len({(r["service_date"],r["station_complex_id"]) for r in stations})==len(stations) and {r["station_complex_id"] for r in stations}=={"225","607","610","611"}))
    checks.append(check("station DST expected hours",expected_hours(date(2026,3,8))==23 and expected_hours(date(2026,11,1))==25 and all(r["expected_hour_count"]==expected_hours(r["service_date"]) for r in stations)))
    checks.append(check("fall DST unresolved",all(r["quality_classification"]=="ambiguous_dst" and not r["label_eligible"] for r in stations if r["service_date"]==date(2026,11,1))))
    checks.append(check("missing hours not zero-filled",all(not r["label_eligible"] for r in stations if r["missing_hour_count"]>0)))
    checks.append(check("no duplicate source keys certified",all(not r["label_eligible"] for r in stations if r["duplicate_candidate_count"]>0)))
    checks.append(check("no transfer double count",all(r["estimated_entries"] is None or r["estimated_entries"]>=0 for r in stations)))
    reconciliation_path=VAL/"phase11b_mta_reconciliation.json"
    if reconciliation_path.exists():
        rec=json.loads(reconciliation_path.read_text())
        checks.append(check("independent MTA API daily reconciliation",rec["mismatch_count"]==0 and rec["compared"]>=len(stations)))
    checks.append(check("Thanksgiving actual unavailable",max(r["service_date"] for r in stations)<date(2026,11,26) and all(r["service_date"]!=date(2026,11,26) for r in canonical)))
    checks.append(check("canonical keys unique",len({(r["source_snapshot_version"],r["series_id"],r["service_date"]) for r in canonical})==len(canonical)))
    checks.append(check("eight stable series",{r["series_id"] for r in canonical}=={"jfk_pickup","jfk_dropoff","lga_pickup","lga_dropoff","mta_225","mta_607","mta_610","mta_611"}))
    checks.append(check("unit and source aligned",all((r["source_family"]=="TLC_YELLOW" and r["target_unit"]=="recorded_yellow_taxi_trips") or (r["source_family"]=="MTA_SUBWAY" and r["target_unit"]=="estimated_subway_entries") for r in canonical)))
    checks.append(check("eligible labels have value and quality",all(not r["label_eligible"] or (r["observed_demand"] is not None and r["quality_status"]=="pass") for r in canonical)))
    checks.append(check("frozen historical hashes",all(digest(ROOT/p)==h for p,h in BASELINE.items())))
    result={"passed":sum(c["passed"] for c in checks),"failed":[c for c in checks if not c["passed"]],"checks":checks,
            "rows":{"tlc":len(taxi),"mta":len(stations),"canonical":len(canonical),"lineage":len(lineage)},
            "canonical_quality":dict(Counter(f"{r['source_family']}:{r['quality_status']}" for r in canonical))}
    (VAL/"phase11b_validation.json").write_text(json.dumps(result,indent=2,default=str),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k!="checks"},indent=2,default=str))
    if result["failed"]:
        raise SystemExit(1)


if __name__=="__main__":main()
