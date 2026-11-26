"""Phase 4 data-contract and leakage assertions over built Parquet tables."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from availability import assumed_available_on
from build_forecast_features import OUT, POLICY_FILE, available_on, calendar_features, load_targets, origin_history, policy_config, weekday_history


def validate() -> dict:
    policy=policy_config()
    con=duckdb.connect()
    tables={name:con.execute(f"SELECT * FROM read_parquet('{(OUT/name).as_posix()}')").df() for name in ("forecast_origins.parquet","calendar_features.parquet","features_recent_data.parquet","features_publication_aware.parquet")}
    con.close()
    origin=tables["forecast_origins.parquet"]
    cal=tables["calendar_features.parquet"]
    a=tables["features_recent_data.parquet"]
    b=tables["features_publication_aware.parquet"]
    targets=load_targets()
    expected=targets.rename(columns={"service_date":"target_date"})[["series_id","target_date","target_value","coverage_status"]]
    assert len(cal)==1461 and cal.target_date.is_unique
    assert len(origin)==23280 and not origin.duplicated(["protocol","series_id","forecast_origin"]).any()
    assert len(a)==len(b)==81480
    assert set(a.series_id)==set(b.series_id)=={"jfk_pickup","jfk_dropoff","lga_pickup","lga_dropoff","mta_225","mta_607","mta_610","mta_611"}
    for table in (a,b):
        assert not table.duplicated(["protocol","series_id","forecast_origin","horizon","target_date"]).any()
        assert table.horizon.between(1,7).all()
        assert (table.target_date==table.forecast_origin+pd.to_timedelta(table.horizon-1,unit="D")).all()
        assert table.groupby(["protocol","series_id","forecast_origin"]).horizon.nunique().eq(7).all()
        assert table.groupby(["series_id","forecast_origin"]).last_observation_available_date.nunique(dropna=False).eq(1).all()
        assert (table.last_observation_available_date.dropna()<table.forecast_origin.loc[table.last_observation_available_date.notna()]).all()
        assert (table.model_fitting_cutoff_date.dropna()<=table.last_observation_available_date.loc[table.model_fitting_cutoff_date.notna()]).all()
        assert table.loc[table.target_date.dt.year.le(2023),"target_split"].eq("train").all()
        assert table.loc[table.target_date.dt.year.eq(2024),"target_split"].eq("validation").all()
        assert table.loc[table.target_date.dt.year.eq(2025),"target_split"].eq("test").all()
        assert table.loc[table.target_split.eq("validation"),"model_fitting_cutoff_date"].dropna().le("2023-12-31").all()
        assert table.loc[table.target_split.eq("test"),"model_fitting_cutoff_date"].dropna().le("2024-12-31").all()
        assert table.loc[~table.label_eligible,"target_date"].eq("2022-01-01").all()
        assert set(table.loc[~table.label_eligible,"series_id"])=={"jfk_dropoff","lga_dropoff"}
        assert table.loc[table.available_observation_count.eq(0),"last_available_value"].isna().all()
        assert table.loc[table.available_observation_count.eq(0),"last_observation_available_date"].isna().all()
        assert table.loc[table.available_observation_count.eq(0),"feature_availability_status"].eq("calendar_only_insufficient_history").all()
        assert table.groupby("series_id").target_unit.nunique().eq(1).all()
        assert table.loc[table.source.eq("TLC"),"target_unit"].eq("recorded_yellow_taxi_trips").all()
        assert table.loc[table.source.eq("MTA"),"target_unit"].eq("estimated_subway_entries").all()
        check=table[["series_id","target_date","target_value","coverage_status"]].merge(expected,on=["series_id","target_date"],validate="many_to_one",suffixes=("_model","_source"))
        assert len(check)==len(table)
        assert check.target_value_model.eq(check.target_value_source).all()
        assert check.coverage_status_model.eq(check.coverage_status_source).all()
    assert a.loc[a.last_observation_available_date.notna(),"last_observation_available_date"].eq(a.loc[a.last_observation_available_date.notna(),"forecast_origin"]-pd.Timedelta(days=1)).all() or a.loc[a.series_id.str.endswith("dropoff") & a.forecast_origin.eq("2022-01-02"),"last_observation_available_date"].isna().all()
    assert b.loc[b.source.eq("MTA") & b.last_observation_available_date.notna(),"last_observation_available_date"].eq(b.loc[b.source.eq("MTA") & b.last_observation_available_date.notna(),"forecast_origin"]-pd.Timedelta(days=28)).all()
    public_tlc=b.loc[b.source.eq("TLC") & b.last_observation_available_date.notna()]
    assert public_tlc.latest_source_month_available.eq(public_tlc.last_observation_available_date.dt.strftime("%Y-%m")).all()
    assert public_tlc.assumed_source_release_date.le(public_tlc.forecast_origin).all()
    # Recompute every available TLC source-month release date from Phase 2's function.
    tlc=targets.loc[targets.source.eq("TLC")].copy()
    tlc["available_on"]=tlc.apply(available_on,axis=1,args=("publication_aware",policy))
    latest=tlc.loc[tlc.available_on.notna(),["series_id","service_date","available_on"]]
    for row in origin.loc[(origin.protocol=="publication_aware") & origin.series_id.str.contains("jfk_|lga_")].itertuples():
        eligible=latest.loc[(latest.series_id==row.series_id)&(latest.available_on<=row.forecast_origin)]
        expected=eligible.service_date.max() if len(eligible) else pd.NaT
        assert (pd.isna(expected) and pd.isna(row.last_observation_available_date)) or expected==row.last_observation_available_date
    registry=pd.read_csv(OUT/"feature_registry.csv")
    assert set(registry.column)==set(a.columns)==set(b.columns)
    assert not registry.loc[registry.column.eq("target_value"),"candidate_predictor"].iloc[0]
    assert not registry.loc[registry.column.eq("target_split"),"candidate_predictor"].iloc[0]
    assert not any(x.startswith("normalized") for x in a.columns)
    assert cal.loc[cal.target_date.eq("2024-11-28"),"is_thanksgiving"].iloc[0]
    assert cal.loc[cal.target_date.eq("2025-12-25"),"is_christmas"].iloc[0]
    assert cal.loc[cal.target_date.eq("2025-12-31"),"is_new_year_eve"].iloc[0]
    assert origin.loc[origin.forecast_origin.eq("2024-03-10"),"issue_timestamp_ny"].str.endswith("-05:00").all()
    assert origin.loc[origin.forecast_origin.eq("2024-03-11"),"issue_timestamp_ny"].str.endswith("-04:00").all()
    assert origin.loc[origin.forecast_origin.eq("2024-11-03"),"issue_timestamp_ny"].str.endswith("-04:00").all()
    assert origin.loc[origin.forecast_origin.eq("2024-11-04"),"issue_timestamp_ny"].str.endswith("-05:00").all()
    manifest=json.loads((OUT/"split_manifest.json").read_text(encoding="utf-8"))
    assert manifest["full_horizon_origins"]==1455
    assert manifest["feature_rows_per_protocol"]==len(a)
    return {"status":"passed","feature_rows_per_protocol":len(a),"origins":len(origin),"calendar_days":len(cal)}


def perturbation_checks() -> dict:
    """Future and unpublished observations cannot change features at an earlier issue."""
    policy=policy_config()
    s=load_targets().loc[lambda x:x.series_id.eq("jfk_pickup")].copy()
    issue=pd.DatetimeIndex([pd.Timestamp("2024-12-25")])
    for protocol in ("recent_data","publication_aware"):
        before=origin_history(s,issue,protocol,policy)
        w_before=weekday_history(s,before,policy)
        changed=s.copy()
        changed.loc[changed.service_date.ge("2024-12-25"),"target_value"] += 1000000
        after=origin_history(changed,issue,protocol,policy)
        w_after=weekday_history(changed,after,policy)
        pd.testing.assert_frame_equal(before,after)
        pd.testing.assert_frame_equal(w_before,w_after)
    hidden=s.copy()
    hidden.loc[hidden.service_date.eq("2024-12-24"),"coverage_status"]="partial"
    normal=origin_history(s,issue,"recent_data",policy)
    masked=origin_history(hidden,issue,"recent_data",policy)
    assert normal.last_observation_available_date.iloc[0]==pd.Timestamp("2024-12-24")
    assert masked.last_observation_available_date.iloc[0]==pd.Timestamp("2024-12-23")
    assert normal.last_available_value.iloc[0]!=masked.last_available_value.iloc[0]
    station=load_targets().loc[lambda x:x.series_id.eq("mta_611")].copy()
    station_changed=station.copy()
    station_changed.loc[station_changed.service_date.ge("2024-12-25"),"target_value"]+=1000000
    for protocol in ("recent_data","publication_aware"):
        pd.testing.assert_frame_equal(origin_history(station,issue,protocol,policy),origin_history(station_changed,issue,protocol,policy))
    # July 2024 TLC file is still unavailable on Dec 27, then eligible Dec 28.
    release=pd.Timestamp(assumed_available_on("2024-07"))
    issues=pd.DatetimeIndex([release-pd.Timedelta(days=1),release])
    changed=s.copy()
    changed.loc[changed.service_date.eq("2024-07-15"),"target_value"] += 1000000
    before=origin_history(s,issues,"publication_aware",policy)
    after=origin_history(changed,issues,"publication_aware",policy)
    assert before.loc[0,"last_available_value"]==after.loc[0,"last_available_value"]
    assert before.loc[0,"recent_28_mean"]==after.loc[0,"recent_28_mean"]
    assert before.loc[1,"recent_28_mean"] != after.loc[1,"recent_28_mean"] or before.loc[1,"last_available_value"] != after.loc[1,"last_available_value"]
    return {"future_perturbation":"passed","recent_observation_mask":"passed","tlc_release_boundary":"passed"}


if __name__=="__main__":
    print(json.dumps({**validate(),**perturbation_checks()},indent=2))
