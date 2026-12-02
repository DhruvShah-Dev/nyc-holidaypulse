"""Build versioned 2026 daily targets from verified immutable source captures."""
from __future__ import annotations

import argparse
import calendar
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
YEAR = 2026
RAW = ROOT / "data/raw/2026"
OUT = ROOT / "data/processed/v2026"
VAL = ROOT / "data/validation"
IDS = ("225", "607", "610", "611")
AIRPORTS = {132: "jfk", 138: "lga"}
NY = ZoneInfo("America/New_York")


def configure_year(year):
    global YEAR, RAW
    if year < 2026:
        raise ValueError("target year must be 2026 or later")
    YEAR = year
    RAW = ROOT / f"data/raw/{year}"


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    table=pa.Table.from_pylist(rows)
    if "airport_zone_id" in table.column_names:
        i=table.column_names.index("airport_zone_id")
        table=table.set_column(i,"airport_zone_id",table.column(i).cast(pa.int32()))
    pq.write_table(table, path, compression="zstd")


def manifest(name):
    return json.loads((RAW / f"{name}_manifest.json").read_text(encoding="utf-8"))


def snapshot_id(items):
    hashes = sorted(items)
    return f"v{YEAR}-" + hashlib.sha256("|".join(hashes).encode()).hexdigest()[:20]


def tlc(dynamic=False):
    m = manifest("tlc")["tlc"]
    months = sorted(int(k[-2:]) for k, v in m.items() if v.get("status") == "verified") if dynamic else list(range(1, 10))
    required = [f"{YEAR}-{i:02d}" for i in range(1, max(months) + 1)]
    if months != list(range(1, max(months) + 1)) or (not dynamic and max(months) != 9) or any(m[k]["status"] != "verified" for k in required):
        raise ValueError("contiguous verified TLC inventory required")
    end_day = date(YEAR+1, 1, 1) if max(months) == 12 else date(YEAR, max(months) + 1, 1)
    legacy = (json.loads((ROOT / "data/validation/tlc_files.json").read_text(encoding="utf-8"))["records"]["2025-12"]
              if YEAR == 2026 else json.loads((ROOT / f"data/raw/{YEAR-1}/tlc_manifest.json").read_text())["tlc"][f"{YEAR-1}-12"])
    if legacy["status"] != "verified":
        raise ValueError("previous December source not verified")
    sources = {k: (ROOT / m[k]["local_path"], m[k]["sha256"]) for k in required}
    dec = ROOT / legacy["local_path"]
    if digest(dec) != legacy["sha256"]:
        raise ValueError("December 2025 source checksum mismatch")
    sources[f"{YEAR-1}-12"] = (dec, legacy["sha256"])
    for k, (path, expected) in sources.items():
        if digest(path) != expected:
            raise ValueError(f"TLC source checksum mismatch: {k}")
    sid = snapshot_id([f"{m[k]['sha256']}|{m[k]['retrieved_at_utc']}|{m[k]['source_url']}" for k in required]
                      + [f"{legacy['sha256']}|{legacy.get('downloaded_at_utc') or legacy.get('retrieved_at_utc')}|{legacy.get('url') or legacy.get('source_url')}"])
    con = duckdb.connect()
    con.execute("SET threads=4")
    quality = []
    lineage = []
    scenario = []
    scenario_daily = []
    schema_base = pq.read_schema(dec)
    first_march = date(YEAR, 3, 1)
    spring_dst = first_march + timedelta(days=(6 - first_march.weekday()) % 7 + 7)
    fields = ["tpep_pickup_datetime", "tpep_dropoff_datetime", "PULocationID", "DOLocationID"]
    for key in sorted(sources):
        path, checksum = sources[key]
        schema = pq.read_schema(path)
        if any(schema.field(x).type != schema_base.field(x).type for x in fields):
            raise ValueError(f"target field type drift: {key}")
        p = path.as_posix().replace("'", "''")
        first = key + "-01"
        y, mm = map(int, key.split("-"))
        last = f"{y+1}-01-01" if mm == 12 else f"{y}-{mm+1:02d}-01"
        con.execute(f"""CREATE OR REPLACE TEMP VIEW t AS
          SELECT tpep_pickup_datetime pu, tpep_dropoff_datetime dr,
                 PULocationID pz, DOLocationID dz,
                 {('request_source' if 'request_source' in schema.names else 'NULL::VARCHAR')} request_source
          FROM read_parquet('{p}')""")
        con.execute(f"""CREATE OR REPLACE TEMP VIEW q AS SELECT *,
          pu >= TIMESTAMP '{first}' AND pu < TIMESTAMP '{last}' in_month,
          dr >= pu chronological,
          dr <= pu + INTERVAL '24 hours' duration_ok,
          (pz IN (132,138) OR dz IN (132,138)) airport_trip
          FROM t""")
        counts = con.execute(f"""SELECT count(*), min(pu), max(pu), min(dr), max(dr),
          count(*) FILTER (WHERE pz=132),count(*) FILTER (WHERE dz=132),
          count(*) FILTER (WHERE pz=138),count(*) FILTER (WHERE dz=138),
          count(*) FILTER (WHERE pz IS NULL),count(*) FILTER (WHERE dz IS NULL),
          count(*) FILTER (WHERE pz <= 0 OR pz > 265),count(*) FILTER (WHERE dz <= 0 OR dz > 265),
          count(*) FILTER (WHERE pu IS NULL),count(*) FILTER (WHERE dr IS NULL),
          count(*) FILTER (WHERE dr < pu),count(*) FILTER (WHERE dr = pu),
          count(*) FILTER (WHERE dr > pu + INTERVAL '24 hours'),
          count(*) FILTER (WHERE NOT in_month),
          count(*) FILTER (WHERE CAST(pu AS DATE) <> CAST(dr AS DATE)),
          count(*) FILTER (WHERE date_trunc('month',pu) <> date_trunc('month',dr)),
          count(*) FILTER (WHERE pz=132 AND dz=132),
          count(*) FILTER (WHERE pz=138 AND dz=138),
          count(*) FILTER (WHERE airport_trip AND in_month AND chronological AND duration_ok),
          count(*) FILTER (WHERE airport_trip AND NOT (in_month AND chronological AND duration_ok)),
          count(*) FILTER (WHERE airport_trip AND NOT in_month),
          count(*) FILTER (WHERE airport_trip AND chronological AND dr > pu + INTERVAL '24 hours'),
          count(*) FILTER (WHERE request_source IS NULL),
          count(*) FILTER (WHERE dr > pu + INTERVAL '12 hours' AND dr <= pu + INTERVAL '24 hours'),
          count(*) FILTER (WHERE CAST(pu AS DATE)=DATE '{spring_dst}' AND airport_trip),
          count(*) FILTER (WHERE CAST(pu AS DATE)=DATE '{spring_dst}' AND EXTRACT(HOUR FROM pu)=2),
          count(*) FILTER (WHERE CAST(dr AS DATE)=DATE '{spring_dst}' AND EXTRACT(HOUR FROM dr)=2)
          FROM q""").fetchone()
        names = ["total_rows","pickup_min","pickup_max","dropoff_min","dropoff_max","jfk_pickup_matches","jfk_dropoff_matches","lga_pickup_matches","lga_dropoff_matches","missing_pickup_zone","missing_dropoff_zone","invalid_pickup_zone","invalid_dropoff_zone","missing_pickup_time","missing_dropoff_time","reversed_time","zero_duration","over_24h","pickup_outside_partition","cross_midnight","cross_month","jfk_same_zone","lga_same_zone","accepted_airport_rows","excluded_airport_rows","airport_outside_partition","airport_over_24h","request_source_null","duration_12_to_24h","airport_pickup_spring_dst_day","pickup_nonexistent_spring_2am","dropoff_nonexistent_spring_2am"]
        row = dict(zip(names, [x.isoformat() if isinstance(x, datetime) else x for x in counts]))
        row.update(partition=key, sha256=checksum, schema_fingerprint=hashlib.sha256(str(schema).encode()).hexdigest())
        quality.append(row)
        # No tuple is treated as a unique trip ID; count exact candidate collisions only.
        dup = con.execute("""SELECT coalesce(sum(n-1),0) FROM (SELECT count(*) n FROM q
          WHERE airport_trip GROUP BY pu,dr,pz,dz HAVING count(*)>1)""").fetchone()[0]
        row["candidate_duplicate_extra_rows"] = int(dup)
        if "request_source" in schema.names:
            row["request_source_values"] = dict(sorted(con.execute("SELECT coalesce(request_source,'<NULL>'),count(*) FROM q GROUP BY 1").fetchall()))
            row["request_source_airport_values"] = dict(sorted(con.execute("SELECT coalesce(request_source,'<NULL>'),count(*) FROM q WHERE airport_trip GROUP BY 1").fetchall()))
        # Primary rule exactly matches the legacy builder, including same-zone counting in both directions.
        for direction, zone_col, ts in (("pickup", "pz", "pu"), ("dropoff", "dz", "dr")):
            for zone in AIRPORTS:
                candidate,candidate_midnight=con.execute(f"SELECT count(*),count(*) FILTER (WHERE EXTRACT(HOUR FROM {ts}) IN (23,0)) FROM q WHERE {zone_col}={zone}").fetchone()
                accepted,accepted_midnight=con.execute(f"SELECT count(*),count(*) FILTER (WHERE EXTRACT(HOUR FROM {ts}) IN (23,0)) FROM q WHERE in_month AND chronological AND duration_ok AND {zone_col}={zone}").fetchone()
                scenario.append({"partition":key,"direction":direction,"airport":AIRPORTS[zone],"scenario":"primary_reconciliation",
                                 "candidate_airport_directional_rows":candidate,"accepted_airport_directional_rows":accepted,
                                 "excluded_airport_directional_rows":candidate-accepted,
                                 "candidate_near_midnight_rows":candidate_midnight,"accepted_near_midnight_rows":accepted_midnight,
                                 "excluded_near_midnight_rows":candidate_midnight-accepted_midnight})
            query = f"""SELECT CAST({ts} AS DATE), {zone_col}, count(*) FROM q
                WHERE in_month AND chronological AND duration_ok AND {zone_col} IN (132,138)
                  AND CAST({ts} AS DATE) BETWEEN DATE '{YEAR}-01-01' AND DATE '{end_day.isoformat()}'
                GROUP BY 1,2 ORDER BY 1,2"""
            for day, zone, n in con.execute(query).fetchall():
                lineage.append({"service_date": day, "series_id": f"{AIRPORTS[zone]}_{direction}",
                                "source_partition": key, "source_sha256": checksum,
                                "recorded_trip_count": n, "source_snapshot_version": sid})
            for label, extra in (("primary", "in_month AND chronological AND duration_ok"),
                                 ("include_out_of_partition", "chronological AND duration_ok"),
                                 ("duration_48h", "in_month AND chronological AND dr <= pu + INTERVAL '48 hours'")):
                q = f"""SELECT count(*), count(*) FILTER (WHERE EXTRACT(HOUR FROM {ts}) IN (23,0))
                    FROM q WHERE {extra} AND {zone_col} IN (132,138)"""
                n,midnight=con.execute(q).fetchone()
                scenario.append({"partition": key, "direction": direction, "scenario": label,
                                 "accepted_airport_directional_rows":n,"accepted_near_midnight_rows":midnight})
                qdaily = f"""SELECT CAST({ts} AS DATE),{zone_col},count(*) FROM q
                    WHERE {extra} AND {zone_col} IN (132,138)
                    AND CAST({ts} AS DATE) BETWEEN DATE '{YEAR}-01-01' AND DATE '{end_day.isoformat()}'
                    GROUP BY 1,2"""
                for d,z,n in con.execute(qdaily).fetchall():
                    scenario_daily.append({"service_date":d,"series_id":f"{AIRPORTS[z]}_{direction}",
                        "partition":key,"scenario":label,"count":n})
        print(f"profiled {key}: {row['total_rows']:,} rows", flush=True)
    write(OUT / "tlc_airport_daily_by_partition.parquet", lineage)
    verified = set(sources)
    by_key = defaultdict(list)
    for r in lineage:
        by_key[(r["service_date"],r["series_id"])].append(r)
    daily = []
    day = date(YEAR,1,1)
    while day <= end_day:
        for airport, zone in (("jfk",132),("lga",138)):
            for direction in ("pickup","dropoff"):
                series = f"{airport}_{direction}"
                required = {day.strftime("%Y-%m")}
                if direction == "dropoff" and day.day == 1:
                    required.add((day-timedelta(days=1)).strftime("%Y-%m"))
                parts = by_key[(day,series)]
                complete = required <= verified
                value = sum(r["recorded_trip_count"] for r in parts) if complete else None
                daily.append({"service_date":day,"series_id":series,"airport":airport.upper(),"airport_zone_id":zone,
                    "direction":direction,"recorded_trip_count":value,"source_snapshot_version":sid,
                    "required_source_partitions":sorted(required),"observed_source_partitions":sorted({r["source_partition"] for r in parts}),
                    "source_checksum_set":{k:sources[k][1] for k in sorted(required & verified)},
                    "coverage_status":"complete_required_files" if complete else "partial_adjacent_partition" if parts else "missing_source_data",
                    "quality_status":"pass" if complete else "review","label_eligible":complete,
                    "quality_flags":["local_wall_clock_assumed","duration_le_24h","pickup_in_partition"]})
        day += timedelta(days=1)
    write(OUT / "tlc_airport_daily.parquet", daily)
    scenario_totals=defaultdict(int)
    for r in scenario_daily:
        scenario_totals[(r["scenario"],r["service_date"],r["series_id"])]+=r["count"]
    deltas=[]
    for (label,d,series),n in scenario_totals.items():
        if label=="primary":
            continue
        base=scenario_totals.get(("primary",d,series),0)
        if n!=base:
            deltas.append({"scenario":label,"service_date":d,"series_id":series,
                           "primary_count":base,"alternative_count":n,"delta":n-base})
    for r in daily:
        if r["direction"]=="dropoff" and r["service_date"].day==1 and r["label_eligible"]:
            prior=(r["service_date"]-timedelta(days=1)).strftime("%Y-%m")
            previous_count=sum(p["recorded_trip_count"] for p in lineage if p["service_date"]==r["service_date"] and p["series_id"]==r["series_id"] and p["source_partition"]==prior)
            if previous_count:
                deltas.append({"scenario":"omit_adjacent_previous_partition","service_date":r["service_date"],
                    "series_id":r["series_id"],"primary_count":r["recorded_trip_count"],
                    "alternative_count":r["recorded_trip_count"]-previous_count,"delta":-previous_count})
    scenario_daily.sort(key=lambda r:(r["service_date"],r["series_id"],r["scenario"],r["partition"]))
    deltas.sort(key=lambda r:(r["service_date"],r["series_id"],r["scenario"]))
    write(OUT/"tlc_cleaning_sensitivity_daily.parquet",scenario_daily)
    (VAL / "phase11b_tlc_quality.json").write_text(json.dumps({"source_snapshot_version":sid,"months":quality,
        "sensitivity":scenario,"sensitivity_daily_deltas":deltas},indent=2,default=str),encoding="utf-8")
    return daily, sources, sid, quality


def expected_hours(day):
    a = datetime.combine(day,datetime.min.time(),NY).astimezone(timezone.utc)
    b = datetime.combine(day+timedelta(days=1),datetime.min.time(),NY).astimezone(timezone.utc)
    return int((b-a).total_seconds()/3600)


def mta():
    records = manifest("mta")["mta"]
    if not records or any(r["status"] != "verified" for r in records.values()):
        raise ValueError("MTA pages incomplete")
    sid = snapshot_id(f"{p['sha256']}|{p['retrieved_at_utc']}|{p['query_url']}"
                      for r in records.values() for p in r["pages"])
    observations = defaultdict(list)
    metadata = defaultdict(Counter)
    categories = Counter()
    payment_rows=Counter();fare_rows=Counter();payment_entries=Counter();fare_entries=Counter()
    latest = date(YEAR,1,1)
    for month, record in sorted(records.items()):
        for p in record["pages"]:
            path = ROOT / p["local_path"]
            if digest(path) != p["sha256"]:
                raise ValueError(f"MTA source checksum mismatch: {path}")
            rows = json.loads(path.read_bytes())
            if len(rows) != p["rows"]:
                raise ValueError("MTA page row count changed")
            for raw in rows:
                station = str(raw["station_complex_id"])
                if station not in IDS or raw["transit_mode"] != "subway":
                    raise ValueError("MTA predicate mismatch")
                day = date.fromisoformat(raw["transit_timestamp"][:10])
                if day.year != YEAR:
                    raise ValueError("MTA out-of-year timestamp")
                latest = max(latest,day)
                observations[(day,station)].append((raw,p))
                metadata[station][(raw.get("station_complex"),raw.get("latitude"),raw.get("longitude"))] += 1
                categories[(station,raw.get("payment_method"),raw.get("fare_class_category"))] += 1
                payment_rows[(station,raw.get("payment_method"))]+=1
                fare_rows[(station,raw.get("fare_class_category"))]+=1
                if raw.get("ridership") is not None:
                    payment_entries[(station,raw.get("payment_method"))]+=float(raw["ridership"])
                    fare_entries[(station,raw.get("fare_class_category"))]+=float(raw["ridership"])
    daily=[]
    day=date(YEAR,1,1)
    while day<=latest:
        for station in IDS:
            items=observations[(day,station)]
            hours={r["transit_timestamp"][11:13] for r,_ in items}
            keys=Counter((r["transit_timestamp"],r.get("payment_method"),r.get("fare_class_category"),r["transit_mode"]) for r,_ in items)
            duplicates=sum(n-1 for n in keys.values() if n>1)
            invalid=sum(1 for r,_ in items if r.get("ridership") is None or float(r["ridership"])<0)
            total=sum(float(r["ridership"]) for r,_ in items if r.get("ridership") is not None)
            transfers=sum(float(r.get("transfers",0) or 0) for r,_ in items)
            hour_totals=defaultdict(float)
            for raw,_ in items:
                if raw.get("ridership") is not None:
                    hour_totals[raw["transit_timestamp"]]+=float(raw["ridership"])
            zero_hours=sum(v==0 for v in hour_totals.values())
            expected=expected_hours(day)
            expected_labels=set(f"{i:02d}" for i in range(24))
            if expected==23:
                expected_labels.discard("02")
            missing_labels=expected_labels-hours
            missing=len(missing_labels)
            if not items: status="missing_source_day"
            elif duplicates: status="duplicate_source_key"
            elif invalid: status="invalid_ridership"
            elif expected==25: status="ambiguous_dst"
            elif expected==23 and "02" in hours: status="ambiguous_dst"
            elif missing: status="partial_hour_coverage"
            elif expected==23 and len(hours)!=23: status="ambiguous_dst"
            else: status="complete_by_observed_hour_coverage"
            eligible=status=="complete_by_observed_hour_coverage"
            pages=sorted({p["sha256"] for _,p in items})
            daily.append({"service_date":day,"station_complex_id":station,"series_id":f"mta_{station}",
                "estimated_entries":total if items else None,"observed_hour_count":len(hours),"expected_hour_count":expected,
                "missing_hour_count":missing,"missing_clock_hours":sorted(missing_labels),"source_row_count":len(items),
                "duplicate_candidate_count":duplicates,"invalid_ridership_count":invalid,"transfer_sum_audit_only":transfers,
                "zero_hour_count":zero_hours,"station_metadata_version":hashlib.sha256(json.dumps(sorted(metadata[station])).encode()).hexdigest()[:16],
                "quality_classification":status,"quality_status":"pass" if eligible else "review",
                "coverage_status":"observed_full_hours" if eligible else status,"label_eligible":eligible,
                "source_dataset_id":"5wq4-mkjj","source_snapshot_version":sid,"source_page_sha256":pages})
        day+=timedelta(days=1)
    write(OUT/"mta_station_daily.parquet",daily)
    audit={"source_snapshot_version":sid,"latest_observed_service_date":latest.isoformat(),"station_days":len(daily),
        "quality_classes":dict(Counter(r["quality_classification"] for r in daily)),
        "metadata_variants":{k:[{"station_complex":x[0],"latitude":x[1],"longitude":x[2],"rows":n} for x,n in v.items()] for k,v in metadata.items()},
        "category_variants":len(categories),
        "payment_breakdown":[{"station_complex_id":s,"payment_method":p,"source_rows":n,"estimated_entries":payment_entries[(s,p)]} for (s,p),n in sorted(payment_rows.items(),key=lambda x:(x[0][0],str(x[0][1])))],
        "fare_breakdown":[{"station_complex_id":s,"fare_class_category":f,"source_rows":n,"estimated_entries":fare_entries[(s,f)]} for (s,f),n in sorted(fare_rows.items(),key=lambda x:(x[0][0],str(x[0][1])))],
        "thanksgiving_observed":latest>=date(YEAR,11,26)}
    (VAL/"phase11b_mta_quality.json").write_text(json.dumps(audit,indent=2),encoding="utf-8")
    return daily,records,sid,audit


def canonical(tlc_rows,tlc_sources,mta_rows,mta_records):
    rows=[]
    for r in tlc_rows:
        rows.append({"schema_version":f"v{YEAR}.1","rule_version":"historical_legacy","source_snapshot_version":r["source_snapshot_version"],
            "service_date":r["service_date"],"series_id":r["series_id"],"source_family":"TLC_YELLOW",
            "location_id":str(r["airport_zone_id"]),"airport_zone_id":r["airport_zone_id"],"station_complex_id":None,
            "direction":r["direction"],"observed_demand":float(r["recorded_trip_count"]) if r["recorded_trip_count"] is not None else None,
            "target_unit":"recorded_yellow_taxi_trips","source_dataset_id":"NYC_TLC_YELLOW",
            "source_partitions_or_query_ids":r["observed_source_partitions"],"source_checksum_set":r["source_checksum_set"],
            "required_source_partitions":r["required_source_partitions"],"observed_source_partitions":r["observed_source_partitions"],
            "quality_flags":r["quality_flags"],"quality_status":r["quality_status"],"coverage_status":r["coverage_status"],
            "label_eligible":r["label_eligible"]})
    mta_page_time={p["sha256"]:p["retrieved_at_utc"] for rec in mta_records.values() for p in rec["pages"]}
    for r in mta_rows:
        pages=r["source_page_sha256"]
        rows.append({"schema_version":f"v{YEAR}.1","rule_version":"mta_observed_hours_v2026.1","source_snapshot_version":r["source_snapshot_version"],
            "service_date":r["service_date"],"series_id":r["series_id"],"source_family":"MTA_SUBWAY",
            "location_id":r["station_complex_id"],"airport_zone_id":None,"station_complex_id":r["station_complex_id"],
            "direction":"entry","observed_demand":r["estimated_entries"],
            "target_unit":"estimated_subway_entries","source_dataset_id":"5wq4-mkjj",
            "source_partitions_or_query_ids":pages,"source_checksum_set":{h:h for h in pages},
            "required_source_partitions":[],"observed_source_partitions":pages,
            "quality_flags":[r["quality_classification"]],"quality_status":r["quality_status"],"coverage_status":r["coverage_status"],
            "label_eligible":r["label_eligible"]})
    for r in rows:
        if r["source_family"]=="TLC_YELLOW":
            captured = dict(manifest("tlc")["tlc"])
            if YEAR > 2026:
                captured.update(json.loads((ROOT / f"data/raw/{YEAR-1}/tlc_manifest.json").read_text())["tlc"])
            times=[v["retrieved_at_utc"] for k,v in captured.items() if k in r["observed_source_partitions"]]
        else:
            times=[mta_page_time[h] for h in r["observed_source_partitions"]]
        first_observed_capture=min(times) if times else None
        if not times:
            if r["source_family"]=="TLC_YELLOW":
                times=[v["retrieved_at_utc"] for v in manifest("tlc")["tlc"].values()]
            else:
                times=list(mta_page_time.values())
        r["retrieved_at_utc"]=max(times)
        r["source_availability_evidence"]={"kind":"project_capture","first_seen_at_utc":first_observed_capture,"last_modified_at_utc":None,
            "assumption_policy":None,"evidence_uri":f"data/raw/{YEAR}/"}
        r["lineage_manifest_sha256"]=hashlib.sha256(json.dumps(r["source_checksum_set"],sort_keys=True).encode()).hexdigest()
    keys=[(r["source_snapshot_version"],r["series_id"],r["service_date"]) for r in rows]
    if len(set(keys))!=len(keys):
        raise ValueError("duplicate canonical key")
    expected={"jfk_pickup","jfk_dropoff","lga_pickup","lga_dropoff",*(f"mta_{i}" for i in IDS)}
    if (YEAR == 2026 and {r["series_id"] for r in rows} != expected) or not {r["series_id"] for r in rows} <= expected:
        raise ValueError("eight-series inventory mismatch")
    if any(r["label_eligible"] and (r["observed_demand"] is None or r["quality_status"]!="pass") for r in rows):
        raise ValueError("ineligible canonical value")
    write(OUT/"canonical_daily_targets.parquet",rows)
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("family",choices=("tlc","mta","all"));a=p.parse_args()
    if a.family in ("tlc","all"): ta,ts,tid,tq=tlc()
    if a.family in ("mta","all"): ma,mr,mid,mq=mta()
    if a.family=="all":
        rows=canonical(ta,ts,ma,mr)
        print(json.dumps({"tlc_days":len(ta),"mta_days":len(ma),"canonical_rows":len(rows),"tlc_snapshot":tid,"mta_snapshot":mid},indent=2))
