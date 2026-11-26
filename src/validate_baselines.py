"""Phase 5 forecast lineage, leakage, metric, and selection checks."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from backtest_baselines import MODELS, OUT, load_features, prior_year_reference, simple_predictions, source_lookup
from build_forecast_features import available_on, load_targets, policy_config
from evaluate_baselines import metric, period_masks, select_benchmarks
from train_baselines import fit_calendar_ridge, predict_calendar_ridge


def validate() -> dict:
    p=pd.read_parquet(OUT/"baseline_predictions.parquet")
    policy=policy_config();targets=load_targets()
    assert len(p)==407680 and set(p.model)==set(MODELS)
    assert set(p.series_id)=={"jfk_pickup","jfk_dropoff","lga_pickup","lga_dropoff","mta_225","mta_607","mta_610","mta_611"}
    assert set(p.protocol)=={"recent_data","publication_aware"}
    assert set(p.horizon)==set(range(1,8))
    key=["protocol","model","series_id","forecast_origin","horizon","target_date"]
    assert not p.duplicated(key).any()
    assert (p.target_date==p.forecast_origin+pd.to_timedelta(p.horizon-1,unit="D")).all()
    assert p.loc[p.target_split.eq("validation"),"target_date"].dt.year.eq(2024).all()
    assert p.loc[p.target_split.eq("test"),"target_date"].dt.year.eq(2025).all()
    assert p.label_eligible.all() and p.actual.notna().all()
    assert p.prediction.notna().sum()==len(p) and p.prediction.ge(0).all()
    expected_counts={"validation":20496,"test":20272}
    for (protocol,model,split),group in p.groupby(["protocol","model","target_split"]):
        assert len(group)==expected_counts[split]
    source=targets.rename(columns={"service_date":"target_date","target_value":"source_value","coverage_status":"source_coverage"})[["series_id","target_date","source_value","source_coverage"]]
    joined=p[["series_id","target_date","actual","coverage_status"]].merge(source,on=["series_id","target_date"],validate="many_to_one")
    assert len(joined)==len(p) and joined.actual.eq(joined.source_value).all() and joined.coverage_status.eq(joined.source_coverage).all()
    horizon_counts=p.groupby(["protocol","model","series_id","forecast_origin"]).horizon.nunique()
    assert horizon_counts.between(1,7).all()
    assert horizon_counts.loc[horizon_counts.index.get_level_values("forecast_origin")>=pd.Timestamp("2024-01-01")].eq(7).all()
    assert p.loc[p.reference_date.notna(),"reference_date"].lt(p.loc[p.reference_date.notna(),"forecast_origin"]).all()
    assert p.loc[p.reference_available_on.notna(),"reference_available_on"].le(p.loc[p.reference_available_on.notna(),"forecast_origin"]).all()
    assert p.loc[p.model.eq("B0_last_available"),"reference_date"].reset_index(drop=True).equals(p.loc[p.model.eq("B0_last_available"),"last_observation_available_date"].reset_index(drop=True))
    b1=p.loc[p.model.eq("B1_same_weekday")]
    assert b1.reference_date.dt.dayofweek.eq(b1.target_date.dt.dayofweek).all()
    assert b1.reference_age_days.eq((b1.forecast_origin-b1.reference_date).dt.days).all()
    b3=p.loc[p.model.eq("B3_prior_year_reference")]
    assert b3.reference_date.eq(b3.target_date.map({d:prior_year_reference(pd.Timestamp(d)) for d in b3.target_date.unique()})).all()
    # Reconcile source policy on every single-reference prediction.
    source_map={(r.series_id,pd.Timestamp(r.service_date)):r for r in targets.itertuples()}
    for row in p.loc[p.model.isin(["B0_last_available","B1_same_weekday","B3_prior_year_reference"])].itertuples():
        source_row=source_map[(row.series_id,pd.Timestamp(row.reference_date))]
        release=available_on(source_row,row.protocol,policy)
        assert release<=row.forecast_origin
        assert source_row.target_value==row.prediction
    ridge=p.loc[p.model.eq("B4_calendar_ridge")]
    assert ridge.model_fit_date.le(ridge.forecast_origin).all()
    assert ridge.model_fit_date.dt.day.eq(1).all()
    assert ridge.train_cutoff_date.le(ridge.model_fit_date).all()
    assert ridge.loc[ridge.target_split.eq("validation"),"train_cutoff_date"].le("2023-12-31").all()
    assert ridge.loc[ridge.target_split.eq("test"),"train_cutoff_date"].le("2024-12-31").all()
    assert ridge.training_rows.ge(90).all()
    assert ridge.loc[ridge.was_clipped,"prediction"].eq(0).all()
    selected=json.loads((OUT/"selected_benchmarks.json").read_text(encoding="utf-8"))
    expected=select_benchmarks(p.loc[p.target_split.eq("validation")])
    assert selected==expected and len(selected["choices"])==16
    metrics=pd.read_csv(OUT/"baseline_metrics.csv")
    for row in metrics.itertuples():
        group=p.loc[p.protocol.eq(row.protocol)&p.model.eq(row.model)&p.series_id.eq(row.series_id)&p.target_split.eq(row.target_split)]
        value=metric(group)
        assert value["eligible_forecasts"]==row.eligible_forecasts
        assert value["predictions_produced"]==row.predictions_produced
        assert np.isclose(value["mae"],row.mae) and np.isclose(value["wape"],row.wape)
    by_horizon=pd.read_csv(OUT/"baseline_metrics_by_horizon.csv")
    for row in by_horizon.iloc[::max(1,len(by_horizon)//20)].itertuples():
        group=p.loc[p.protocol.eq(row.protocol)&p.model.eq(row.model)&p.series_id.eq(row.series_id)&p.target_split.eq(row.target_split)&p.horizon.eq(row.horizon)]
        value=metric(group)
        assert value["eligible_forecasts"]==row.eligible_forecasts and np.isclose(value["wape"],row.wape)
    holiday=pd.read_csv(OUT/"baseline_holiday_metrics.csv")
    for name,mask in period_masks(p).items():
        if name=="all":continue
        assert holiday.loc[holiday.period.eq(name),"eligible_forecasts"].sum()==int(mask.sum())
    cover=pd.read_csv(OUT/"baseline_coverage.csv")
    assert cover.eligible_forecasts.sum()==len(p)
    assert cover.predictions_produced.sum()==p.prediction.notna().sum()
    assert cover.missing_predictions.sum()==0
    matched=pd.read_csv(OUT/"matched_protocol_by_model.csv")
    assert matched.matched_forecasts.gt(0).all()
    assert set(matched.model)==set(MODELS)
    assert matched.groupby(["model","target_split"]).matched_forecasts.sum().to_dict()=={(model,split):count for model in MODELS for split,count in (("validation",20496),("test",20272))}
    return {"status":"passed","prediction_rows":len(p),"all_model_coverage":1.0,"selected_policies":16}


def perturbation_check() -> dict:
    policy=policy_config()
    targets=load_targets()
    issue=pd.Timestamp("2024-12-25")
    for protocol in ("recent_data","publication_aware"):
        base=load_features(protocol).loc[lambda x:x.forecast_origin.eq(issue)&x.series_id.eq("jfk_pickup")&x.target_split.eq("validation")].copy()
        lookup=source_lookup(targets,protocol,policy)
        before=simple_predictions(base,lookup).sort_values(["model","horizon"]).reset_index(drop=True)
        altered=targets.copy()
        altered.loc[altered.series_id.eq("jfk_pickup")&altered.service_date.ge(issue),"target_value"]+=1000000
        after=simple_predictions(base,source_lookup(altered,protocol,policy)).sort_values(["model","horizon"]).reset_index(drop=True)
        assert before.prediction.equals(after.prediction)
        original=targets.loc[targets.series_id.eq("jfk_pickup")]
        changed=altered.loc[altered.series_id.eq("jfk_pickup")]
        fit_date=pd.Timestamp("2024-12-01")
        m1,meta1=fit_calendar_ridge(original,protocol,fit_date,"validation",policy)
        m2,meta2=fit_calendar_ridge(changed,protocol,fit_date,"validation",policy)
        v1,_=predict_calendar_ridge(m1,base)
        v2,_=predict_calendar_ridge(m2,base)
        assert np.array_equal(v1,v2) and meta1==meta2
    # A pre-issue but unpublished TLC value must not enter the publication-aware fit.
    altered=targets.copy()
    altered.loc[altered.series_id.eq("jfk_pickup")&altered.service_date.eq("2024-07-15"),"target_value"]+=1000000
    original=targets.loc[targets.series_id.eq("jfk_pickup")]
    changed=altered.loc[altered.series_id.eq("jfk_pickup")]
    m1,meta1=fit_calendar_ridge(original,"publication_aware",pd.Timestamp("2024-12-01"),"test",policy)
    m2,meta2=fit_calendar_ridge(changed,"publication_aware",pd.Timestamp("2024-12-01"),"test",policy)
    assert np.array_equal(predict_calendar_ridge(m1,base)[0],predict_calendar_ridge(m2,base)[0]) and meta1==meta2
    return {"future_observation_perturbation":"passed"}


if __name__=="__main__":
    print(json.dumps({**validate(),**perturbation_check()},indent=2))
