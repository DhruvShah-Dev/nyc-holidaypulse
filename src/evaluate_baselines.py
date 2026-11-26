"""Metrics, matched comparisons, and validation-only benchmark selection."""
from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

PRIORITY={"B1_same_weekday":0,"B3_prior_year_reference":1,"B2_weekday_median":2,"B4_calendar_ridge":3,"B0_last_available":4}
MIN_COVERAGE=0.95
KEY=["series_id","forecast_origin","horizon","target_date","target_split"]


def metric(data: pd.DataFrame) -> dict:
    eligible=data.loc[data.label_eligible & data.actual.notna()]
    predicted=eligible.loc[eligible.prediction.notna()]
    n=len(predicted);denom=float(predicted.actual.abs().sum())
    if n:
        error=predicted.prediction.to_numpy()-predicted.actual.to_numpy()
        return {"eligible_forecasts":len(eligible),"predictions_produced":n,"missing_predictions":len(eligible)-n,"prediction_coverage":n/len(eligible) if len(eligible) else np.nan,"mae":float(np.mean(np.abs(error))),"rmse":float(np.sqrt(np.mean(error**2))),"wape":float(np.abs(error).sum()/denom) if denom>0 else np.nan,"mean_bias":float(error.mean()),"percentage_bias":float(error.sum()/denom) if denom>0 else np.nan,"mean_reference_age_days":float(predicted.reference_age_days.mean()) if predicted.reference_age_days.notna().any() else np.nan,"clipped_predictions":int(predicted.was_clipped.sum())}
    return {"eligible_forecasts":len(eligible),"predictions_produced":0,"missing_predictions":len(eligible),"prediction_coverage":0.0 if len(eligible) else np.nan,"mae":np.nan,"rmse":np.nan,"wape":np.nan,"mean_bias":np.nan,"percentage_bias":np.nan,"mean_reference_age_days":np.nan,"clipped_predictions":0}


def metrics_by(data: pd.DataFrame, fields: list[str]) -> pd.DataFrame:
    return pd.DataFrame([{**dict(zip(fields,key if isinstance(key,tuple) else (key,))),**metric(group)} for key,group in data.groupby(fields,dropna=False,sort=True)])


def select_benchmarks(validation: pd.DataFrame) -> dict:
    assert validation.target_split.eq("validation").all()
    choices=[]
    for (protocol,series),group in validation.groupby(["protocol","series_id"],sort=True):
        eligible=group.loc[group.label_eligible]
        denominator=eligible.loc[eligible.model.eq("B0_last_available"),KEY].drop_duplicates().shape[0]
        coverage=eligible.groupby("model").prediction.apply(lambda x:x.notna().sum()/denominator).to_dict()
        candidates=[name for name,value in coverage.items() if value>=MIN_COVERAGE]
        if not candidates:
            raise ValueError(f"No baseline reaches {MIN_COVERAGE:.0%} coverage for {protocol}/{series}")
        subset=eligible.loc[eligible.model.isin(candidates)]
        counts=subset.loc[subset.prediction.notna()].groupby(KEY).model.nunique()
        common_keys=counts.loc[counts.eq(len(candidates))].index
        if len(common_keys)==0:
            raise ValueError("No common prediction sample")
        matched=subset.set_index(KEY).loc[common_keys].reset_index()
        scores=metrics_by(matched,["model"])
        scores["priority"]=scores.model.map(PRIORITY)
        winner=scores.sort_values(["wape","mae","priority","model"]).iloc[0]
        choices.append({"protocol":protocol,"series_id":series,"chosen_model":winner.model,"selection_metric":"WAPE on common 2024 validation rows","validation_wape":float(winner.wape),"validation_mae":float(winner.mae),"matched_forecasts":len(common_keys),"eligible_forecasts":denominator,"chosen_model_coverage":coverage[winner.model],"candidate_models":candidates,"tie_break":"MAE then fixed B1,B3,B2,B4,B0 priority"})
    return {"locked_on":"2024 validation only","minimum_coverage":MIN_COVERAGE,"selection_population":"common eligible origin/target/horizon rows among models meeting coverage threshold","choices":choices}


def period_masks(data: pd.DataFrame) -> dict[str,pd.Series]:
    any_holiday=data[["within_7d_thanksgiving","within_7d_christmas","within_7d_new_year"]].any(axis=1)
    return {"all":pd.Series(True,index=data.index),"nonholiday":~any_holiday,"holiday_any_15":any_holiday,"thanksgiving_15":data.within_7d_thanksgiving,"christmas_15":data.within_7d_christmas,"new_year_15":data.within_7d_new_year,"thanksgiving_day":data.is_thanksgiving,"christmas_day":data.is_christmas,"new_year_day":data.is_new_year,"holiday_season":data.holiday_season}


def matched_model_sample(data: pd.DataFrame) -> pd.DataFrame:
    eligible=data.loc[data.label_eligible & data.actual.notna()]
    count=eligible.loc[eligible.prediction.notna()].groupby(["protocol"]+KEY).model.nunique()
    keys=count.loc[count.eq(5)].index
    return eligible.set_index(["protocol"]+KEY).loc[keys].reset_index()


def protocol_comparison(data: pd.DataFrame, selected: dict | None = None) -> pd.DataFrame:
    d=data.loc[data.label_eligible & data.prediction.notna()].copy()
    if selected is not None:
        choice={(x["protocol"],x["series_id"]):x["chosen_model"] for x in selected["choices"]}
        d=d.loc[d.apply(lambda row:row.model==choice[(row.protocol,row.series_id)],axis=1)]
        d["model"]="validation_selected"
    a=d.loc[d.protocol.eq("recent_data")]
    b=d.loc[d.protocol.eq("publication_aware")]
    keys=["model"]+KEY
    paired=a.merge(b,on=keys,validate="one_to_one",suffixes=("_a","_b"))
    rows=[]
    for (model,series,split),g in paired.groupby(["model","series_id","target_split"],sort=True):
        actual=g.actual_a.to_numpy()
        assert np.array_equal(actual,g.actual_b.to_numpy())
        denom=np.abs(actual).sum()
        rows.append({"model":model,"series_id":series,"target_split":split,"matched_forecasts":len(g),"a_wape":np.abs(g.prediction_a-actual).sum()/denom,"b_wape":np.abs(g.prediction_b-actual).sum()/denom,"b_minus_a_wape":(np.abs(g.prediction_b-actual).sum()-np.abs(g.prediction_a-actual).sum())/denom,"a_mae":np.abs(g.prediction_a-actual).mean(),"b_mae":np.abs(g.prediction_b-actual).mean(),"a_mean_reference_age":g.reference_age_days_a.mean(),"b_mean_reference_age":g.reference_age_days_b.mean()})
    return pd.DataFrame(rows)


def evaluate(predictions: pd.DataFrame, selected: dict, out: Path) -> dict:
    overall=metrics_by(predictions,["protocol","model","series_id","target_split"])
    overall.to_csv(out/"baseline_metrics.csv",index=False)
    metrics_by(predictions,["protocol","model","series_id","target_split","horizon"]).to_csv(out/"baseline_metrics_by_horizon.csv",index=False)
    metrics_by(predictions,["protocol","model","source_category","target_split"]).to_csv(out/"baseline_category_metrics.csv",index=False)
    metrics_by(predictions,["protocol","model","target_year"]).to_csv(out/"baseline_year_metrics.csv",index=False)
    overall[["protocol","model","series_id","target_split","eligible_forecasts","predictions_produced","missing_predictions","prediction_coverage","mean_reference_age_days","clipped_predictions"]].to_csv(out/"baseline_coverage.csv",index=False)
    holiday=[]
    for name,mask in period_masks(predictions).items():
        if name=="all":continue
        table=metrics_by(predictions.loc[mask],["protocol","model","series_id","target_split"])
        table.insert(0,"period",name)
        holiday.append(table)
    pd.concat(holiday,ignore_index=True).to_csv(out/"baseline_holiday_metrics.csv",index=False)
    category_holiday=[]
    for name,mask in period_masks(predictions).items():
        if name=="all":continue
        table=metrics_by(predictions.loc[mask],["protocol","model","source_category","target_split"])
        table.insert(0,"period",name)
        category_holiday.append(table)
    pd.concat(category_holiday,ignore_index=True).to_csv(out/"baseline_holiday_category_metrics.csv",index=False)
    matched=matched_model_sample(predictions)
    matched_overall=metrics_by(matched,["protocol","model","series_id","target_split"])
    matched_overall.to_csv(out/"matched_model_metrics.csv",index=False)
    matched_holiday=[]
    for name,mask in period_masks(matched).items():
        if name=="all":continue
        table=metrics_by(matched.loc[mask],["protocol","model","series_id","target_split"])
        table.insert(0,"period",name)
        matched_holiday.append(table)
    pd.concat(matched_holiday,ignore_index=True).to_csv(out/"matched_holiday_metrics.csv",index=False)
    protocol_comparison(predictions).to_csv(out/"matched_protocol_by_model.csv",index=False)
    choice={(x["protocol"],x["series_id"]):x["chosen_model"] for x in selected["choices"]}
    selected_rows=predictions.loc[[model==choice[(proto,series)] for model,proto,series in zip(predictions.model,predictions.protocol,predictions.series_id)]]
    metrics_by(selected_rows,["protocol","series_id","target_split"]).to_csv(out/"selected_benchmark_metrics.csv",index=False)
    metrics_by(selected_rows,["protocol","source_category","target_split","horizon"]).to_csv(out/"selected_benchmark_by_horizon.csv",index=False)
    protocol_comparison(predictions,selected).to_csv(out/"matched_selected_protocols.csv",index=False)
    return {"predictions":len(predictions),"eligible_rows":int(predictions.label_eligible.sum()),"predicted_rows":int(predictions.prediction.notna().sum()),"matched_all_model_rows":len(matched),"selected_policies":len(selected["choices"])}
