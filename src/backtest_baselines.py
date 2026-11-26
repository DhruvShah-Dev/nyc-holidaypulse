"""Rolling-origin baseline predictions for Phase 4's fixed seven-day grid."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from availability import assumed_available_on
from build_forecast_features import ROOT, available_on, load_targets, policy_config
from build_holiday_calendar import thanksgiving
from train_baselines import MODEL_ID, fit_calendar_ridge, predict_calendar_ridge

OUT = ROOT / "data" / "forecasts" / "baselines"
MODELS = ["B0_last_available","B1_same_weekday","B2_weekday_median","B3_prior_year_reference",MODEL_ID]
KEEP = ["protocol","model","series_id","forecast_origin","target_date","horizon","target_split","target_year","source_category","target_unit","actual","prediction","label_eligible","coverage_status","quality_flag","feature_availability_status","last_observation_available_date","reference_date","reference_available_on","reference_age_days","model_fit_date","train_cutoff_date","training_rows","prediction_status","was_clipped","is_thanksgiving","is_christmas","is_new_year","within_7d_thanksgiving","within_7d_christmas","within_7d_new_year","holiday_season","issue_timestamp_ny","source_policy"]


def load_features(protocol: str) -> pd.DataFrame:
    filename = "features_recent_data.parquet" if protocol == "recent_data" else "features_publication_aware.parquet"
    con=duckdb.connect()
    d=con.execute(f"SELECT * FROM read_parquet('{(ROOT/'data'/'features'/filename).as_posix()}') WHERE target_split IN ('validation','test')").df()
    con.close()
    assert d.protocol.eq(protocol).all()
    assert not d.duplicated(["protocol","series_id","forecast_origin","horizon","target_date"]).any()
    assert set(d.series_id)=={"jfk_pickup","jfk_dropoff","lga_pickup","lga_dropoff","mta_225","mta_607","mta_610","mta_611"}
    assert d.horizon.between(1,7).all()
    return d


def prior_year_reference(target: pd.Timestamp) -> pd.Timestamp:
    """Event-relative prior-year date within ±7; otherwise prior same weekday (364d)."""
    anchors=[]
    for year in (target.year-1,target.year,target.year+1):
        anchors.extend([("thanksgiving",thanksgiving(year)),("christmas",pd.Timestamp(year,12,25)),("new_year",pd.Timestamp(year,1,1))])
    distance,name,relative,anchor_year=min((abs((target-anchor).days),name,(target-anchor).days,anchor.year) for name,anchor in anchors)
    if distance > 7:
        return target-pd.Timedelta(days=364)
    prior_anchor = thanksgiving(anchor_year-1) if name=="thanksgiving" else pd.Timestamp(anchor_year-1,12,25) if name=="christmas" else pd.Timestamp(anchor_year-1,1,1)
    return prior_anchor+pd.Timedelta(days=relative)


def source_lookup(targets: pd.DataFrame, protocol: str, policy: dict) -> dict:
    t=targets.copy()
    t["available_on"] = t.apply(available_on,axis=1,args=(protocol,policy))
    return {(row.series_id,pd.Timestamp(row.service_date)):(float(row.target_value),pd.Timestamp(row.available_on) if pd.notna(row.available_on) else pd.NaT) for row in t.itertuples()}


def common_frame(base: pd.DataFrame, model: str) -> pd.DataFrame:
    p=base.copy()
    p["model"]=model
    p["actual"]=p.target_value
    p["target_year"]=p.target_date.dt.year
    p["source_category"]=p.source_category
    p["reference_date"]=pd.NaT
    p["reference_available_on"]=pd.NaT
    p["reference_age_days"]=np.nan
    p["model_fit_date"]=pd.NaT
    p["train_cutoff_date"]=p.last_observation_available_date
    p["training_rows"]=np.nan
    p["was_clipped"]=False
    return p


def simple_predictions(base: pd.DataFrame, lookup: dict) -> pd.DataFrame:
    result=[]
    # B0 and B2 are direct origin-safe Phase 4 values.
    for model,feature in [("B0_last_available","last_available_value"),("B2_weekday_median","historical_same_weekday_median")]:
        p=common_frame(base,model)
        p["prediction"]=p[feature]
        if model=="B0_last_available":
            p["reference_date"]=p.last_observation_available_date
            p["reference_age_days"]=(p.forecast_origin-p.reference_date).dt.days
        p["prediction_status"]=np.where(p.prediction.notna(),"predicted","missing_history")
        result.append(p[KEEP])
    # B1 reference is the latest *eligible* day with target weekday.
    p=common_frame(base,"B1_same_weekday")
    cutoff=p.last_observation_available_date
    offset=(cutoff.dt.dayofweek-p.target_date.dt.dayofweek)%7
    p["reference_date"]=cutoff-pd.to_timedelta(offset,unit="D")
    refs=[lookup.get((s,d),(np.nan,pd.NaT)) if pd.notna(d) else (np.nan,pd.NaT) for s,d in zip(p.series_id,p.reference_date)]
    p["prediction"]=[x[0] if pd.notna(x[1]) and x[1]<=issue else np.nan for x,issue in zip(refs,p.forecast_origin)]
    p["reference_available_on"]=[x[1] for x in refs]
    p["reference_age_days"]=(p.forecast_origin-p.reference_date).dt.days
    p["prediction_status"]=np.where(p.prediction.notna(),"predicted","missing_history")
    # Phase 4's horizon-specific value must match the independently resolved reference.
    assert np.allclose(p.prediction,p.last_available_same_weekday_value,equal_nan=True)
    result.append(p[KEEP])
    # B3 deterministic prior-year reference; absent/unpublished references remain null.
    p=common_frame(base,"B3_prior_year_reference")
    date_map={d:prior_year_reference(pd.Timestamp(d)) for d in p.target_date.unique()}
    p["reference_date"]=p.target_date.map(date_map)
    refs=[lookup.get((s,d),(np.nan,pd.NaT)) for s,d in zip(p.series_id,p.reference_date)]
    p["prediction"]=[x[0] if pd.notna(x[1]) and x[1]<=issue else np.nan for x,issue in zip(refs,p.forecast_origin)]
    p["reference_available_on"]=[x[1] for x in refs]
    p["reference_age_days"]=(p.forecast_origin-p.reference_date).dt.days
    p["prediction_status"]=np.where(p.prediction.notna(),"predicted","reference_unavailable")
    result.append(p[KEEP])
    return pd.concat(result,ignore_index=True)


def ridge_predictions(base: pd.DataFrame, targets: pd.DataFrame, protocol: str, policy: dict) -> pd.DataFrame:
    p=common_frame(base,MODEL_ID)
    p["prediction"]=np.nan
    p["prediction_status"]="insufficient_training_history"
    p["fit_month"] = p.forecast_origin.dt.to_period("M").dt.to_timestamp()
    groups=p.groupby(["series_id","target_split","fit_month"],sort=True).groups
    series={name:g for name,g in targets.groupby("series_id")}
    for (name,split,fit_date),indices in groups.items():
        model,meta=fit_calendar_ridge(series[name],protocol,pd.Timestamp(fit_date),split,policy)
        p.loc[indices,"model_fit_date"]=fit_date
        p.loc[indices,"train_cutoff_date"]=meta["train_cutoff"]
        p.loc[indices,"training_rows"]=meta["training_rows"]
        if model is None:
            continue
        values,clipped=predict_calendar_ridge(model,p.loc[indices])
        p.loc[indices,"prediction"]=values
        p.loc[indices,"was_clipped"]=clipped
        p.loc[indices,"prediction_status"]="predicted"
    return p[KEEP]


def predict_split(protocol: str, split: str, targets: pd.DataFrame, policy: dict) -> pd.DataFrame:
    base=load_features(protocol).loc[lambda x:x.target_split.eq(split)].reset_index(drop=True)
    lookup=source_lookup(targets,protocol,policy)
    result=pd.concat([simple_predictions(base,lookup),ridge_predictions(base,targets,protocol,policy)],ignore_index=True)
    assert len(result)==len(base)*len(MODELS)
    assert not result.duplicated(["protocol","model","series_id","forecast_origin","horizon","target_date"]).any()
    return result


def save_parquet(data: pd.DataFrame, path: Path) -> None:
    con=duckdb.connect();con.register("rows",data)
    con.execute(f"COPY rows TO '{path.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.close()


def run() -> dict:
    from evaluate_baselines import evaluate, select_benchmarks
    OUT.mkdir(parents=True,exist_ok=True)
    policy=policy_config()
    targets=load_targets()
    # Lock model selection before constructing any test prediction or metric.
    validation=pd.concat([predict_split(proto,"validation",targets,policy) for proto in ("recent_data","publication_aware")],ignore_index=True)
    selected=select_benchmarks(validation)
    (OUT/"selected_benchmarks.json").write_text(json.dumps(selected,indent=2),encoding="utf-8")
    test=pd.concat([predict_split(proto,"test",targets,policy) for proto in ("recent_data","publication_aware")],ignore_index=True)
    all_predictions=pd.concat([validation,test],ignore_index=True)
    save_parquet(all_predictions,OUT/"baseline_predictions.parquet")
    evaluation=evaluate(all_predictions,selected,OUT)
    metadata={"models":MODELS,"issue_convention":"00:00 America/New_York; horizon 1 is issue date","fit_schedule":"first day of each forecast-origin month; labels available at that date only","ridge_alpha":10.0,"ridge_min_training_days":90,"selection":"2024 validation only; common sample; minimum 95% prediction coverage; WAPE then MAE then fixed priority","validation_prediction_rows":len(validation),"test_prediction_rows":len(test),"total_prediction_rows":len(all_predictions),"selected_file":"selected_benchmarks.json","availability_policy":policy,"evaluation":evaluation}
    (OUT/"baseline_run_metadata.json").write_text(json.dumps(metadata,indent=2),encoding="utf-8")
    return metadata


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
