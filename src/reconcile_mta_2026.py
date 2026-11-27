"""Independently reconcile captured station-hour sums to bounded MTA API daily aggregates."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
import requests

from build_2026_targets import ROOT, RAW, OUT, VAL


def main():
    latest=json.loads((VAL/"phase11b_mta_quality.json").read_text())["latest_observed_service_date"]
    where=("transit_timestamp >= '2025-12-30T00:00:00' AND "
           f"transit_timestamp < '{latest}T23:59:59.999' AND transit_mode='subway' "
           "AND station_complex_id in ('225','607','610','611')")
    params={"$select":"date_trunc_ymd(transit_timestamp) as service_date,station_complex_id,sum(ridership) as entries,count(*) as source_rows",
            "$where":where,"$group":"service_date,station_complex_id","$order":"service_date,station_complex_id","$limit":5000}
    r=requests.get("https://data.ny.gov/resource/5wq4-mkjj.json",params=params,timeout=180,
                   headers={"User-Agent":"NYC-HolidayPulse/Phase11B reconciliation"})
    r.raise_for_status()
    rows=r.json()
    if len(rows)>=5000:
        raise ValueError("aggregate response may be truncated")
    h=hashlib.sha256(r.content).hexdigest()
    path=RAW/"mta"/"aggregate_reconciliation"/h/"daily.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()!=h:
        raise ValueError("immutable aggregate response mismatch")
    if not path.exists():path.write_bytes(r.content)
    new={(str(x["service_date"]),x["station_complex_id"]):x for x in pq.read_table(OUT/"mta_station_daily.parquet").to_pylist()}
    old={(str(x["service_date"]),x["station_complex_id"]):x for x in pq.read_table(ROOT/"data/processed/mta_station_daily.parquet").to_pylist() if str(x["service_date"])>="2025-12-30"}
    mismatches=[]; compared=0
    for raw in rows:
        key=(raw["service_date"][:10],str(raw["station_complex_id"]))
        target=new.get(key) if key[0]>="2026-01-01" else old.get(key)
        if target is None:
            mismatches.append({"key":key,"reason":"missing target"});continue
        actual=float(raw["entries"])
        expected=target["estimated_entries"]
        compared+=1
        if abs(actual-expected)>1e-6:
            mismatches.append({"key":key,"api_entries":actual,"captured_entries":expected})
    result={"query_url":r.url,"response_sha256":h,"local_path":str(path.relative_to(ROOT)).replace("\\","/"),
        "retrieved_at_utc":datetime.now(timezone.utc).isoformat(),"rows":len(rows),"compared":compared,
        "mismatch_count":len(mismatches),"mismatches":mismatches[:100],"comparison_scope":"2025-12-30 through latest 2026 service date"}
    (VAL/"phase11b_mta_reconciliation.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("mismatches","query_url")},indent=2))
    if mismatches:raise SystemExit(1)


if __name__=="__main__":main()
