"""Leakage-controlled Phase 6 data assembly and estimators."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import ElasticNet
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from build_forecast_features import ROOT, available_on, load_targets, policy_config

OUT = ROOT / "data" / "forecasts" / "advanced"
MODEL_DIR = ROOT / "models" / "advanced"
KEY = ["protocol", "series_id", "forecast_origin", "horizon", "target_date"]
BASE = ["year", "month", "quarter", "day_of_month", "day_of_week", "is_weekend", "day_of_year", "iso_week", "annual_sin", "annual_cos", "horizon"]
HOLIDAY = ["holiday_season", "days_from_thanksgiving", "is_thanksgiving", "days_from_christmas_eve", "is_christmas_eve", "days_from_christmas", "is_christmas", "days_from_new_year_eve", "is_new_year_eve", "days_from_new_year", "is_new_year", "within_7d_thanksgiving", "day_before_thanksgiving", "day_after_thanksgiving", "within_7d_christmas", "day_before_christmas", "day_after_christmas", "within_7d_new_year", "day_before_new_year", "day_after_new_year"]
HISTORY = ["last_available_value", "lag7_before_last", "lag14_before_last", "lag28_before_last", "recent_7_mean", "recent_7_median", "recent_7_std", "recent_28_mean", "recent_28_median", "recent_28_std", "previous_complete_week_total", "last_available_same_weekday_value", "historical_same_weekday_median", "historical_same_weekday_count"]
COMPARABLE = ["historical_comparable_holiday_median", "historical_comparable_holiday_count"]
GROUPS = {"A0": BASE, "A1": BASE + HOLIDAY, "A2": BASE + HOLIDAY + HISTORY, "A3": BASE + HOLIDAY + HISTORY + ["history_age_days"], "A4": BASE + HOLIDAY + HISTORY + ["history_age_days"] + COMPARABLE}
SEARCH = {"M1_elastic_net": [{"alpha": 0.001, "l1_ratio": 0.3}, {"alpha": 0.01, "l1_ratio": 0.7}], "M2_hist_gradient_boosting": [{"max_iter": 80, "max_leaf_nodes": 15, "learning_rate": 0.08}, {"max_iter": 120, "max_leaf_nodes": 31, "learning_rate": 0.05}], "M3_lightgbm": [{"n_estimators": 120, "num_leaves": 15, "max_depth": -1, "learning_rate": 0.05, "min_child_samples": 30, "reg_lambda": 2.0}, {"n_estimators": 180, "num_leaves": 31, "max_depth": -1, "learning_rate": 0.05, "min_child_samples": 50, "reg_lambda": 5.0}]}


def registry_check() -> None:
    registry = pd.read_csv(ROOT / "data/features/feature_registry.csv").set_index("column")
    used = set(GROUPS["A4"])
    if not used.issubset(registry.index) or not registry.loc[list(used), "candidate_predictor"].all():
        raise ValueError("Unregistered or forbidden feature")
    if "target_value" in used or "target_split" in used:
        raise ValueError("Label leakage")


def load_features(protocol: str) -> pd.DataFrame:
    filename = "features_recent_data.parquet" if protocol == "recent_data" else "features_publication_aware.parquet"
    with duckdb.connect() as con:
        frame = con.execute(f"SELECT * FROM read_parquet('{(ROOT/'data'/'features'/filename).as_posix()}')").df()
    frame["label_eligible"] = frame.label_eligible.astype(bool)
    return frame


def eligible_training(frame: pd.DataFrame, protocol: str, fit_date: pd.Timestamp, cap: pd.Timestamp, availability: pd.DataFrame) -> pd.DataFrame:
    """Training labels and their issue snapshots must predate the fixed fit date."""
    d = frame.merge(availability, on=["series_id", "target_date"], validate="many_to_one")
    d = d.loc[d.label_eligible & d.target_date.le(cap) & d.forecast_origin.lt(fit_date) & d.label_available_on.le(fit_date)].copy()
    if d.empty or d.target_date.max() > cap or d.label_available_on.max() > fit_date:
        raise ValueError("Invalid training cutoff")
    return d


def label_availability(protocol: str) -> pd.DataFrame:
    target = load_targets()
    policy = policy_config()
    target["label_available_on"] = target.apply(available_on, axis=1, args=(protocol, policy))
    return target.rename(columns={"service_date": "target_date"})[["series_id", "target_date", "label_available_on"]]


def design(frame: pd.DataFrame, group: str, pooled: bool, family_series: list[str]) -> pd.DataFrame:
    x = frame[GROUPS[group]].astype(float).copy()
    if pooled and group in {"A3", "A4"}:
        for series in family_series:
            x["series_" + series] = frame.series_id.eq(series).astype(float).to_numpy()
    return x.replace([np.inf, -np.inf], np.nan)


def scale_map(train: pd.DataFrame) -> dict[str, float]:
    scales = train.groupby("series_id").target_value.median().to_dict()
    if any(not np.isfinite(x) or x <= 0 for x in scales.values()):
        raise ValueError("Invalid train-only scale")
    return {str(k): float(v) for k, v in scales.items()}


def fit_model(name: str, params: dict, x: pd.DataFrame, y: np.ndarray):
    if name == "M1_elastic_net":
        model = Pipeline([("impute", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)), ("scale", StandardScaler()), ("estimate", ElasticNet(**params, max_iter=3000, tol=1e-3, random_state=42))])
    elif name == "M2_hist_gradient_boosting":
        model = HistGradientBoostingRegressor(**params, l2_regularization=1.0, random_state=42)
    elif name == "M3_lightgbm":
        model = LGBMRegressor(**params, random_state=42, deterministic=True, force_col_wise=True, n_jobs=1, verbosity=-1)
    else:
        raise ValueError(name)
    model.fit(x, y)
    return model


def fit_predict(train: pd.DataFrame, score: pd.DataFrame, name: str, params: dict, group: str, pooled: bool, family_series: list[str]):
    scales = scale_map(train)
    xtrain = design(train, group, pooled, family_series)
    xscore = design(score, group, pooled, family_series)
    y = train.target_value.to_numpy(dtype=float) / train.series_id.map(scales).to_numpy(dtype=float)
    model = fit_model(name, params, xtrain, y)
    raw = model.predict(xscore) * score.series_id.map(scales).to_numpy(dtype=float)
    predictions = np.maximum(raw, 0.0)
    return model, predictions, {"scales": scales, "features": list(xtrain.columns), "training_rows": len(train), "train_cutoff_date": str(train.target_date.max().date()), "latest_label_available_on": str(train.label_available_on.max().date()), "clipped_count": int((raw < 0).sum())}


def prediction_frame(score: pd.DataFrame, prediction: np.ndarray, model_id: str, fit_date: pd.Timestamp, training: dict) -> pd.DataFrame:
    d = score[KEY + ["target_split", "source_category", "target_unit", "target_value", "label_eligible", "within_7d_thanksgiving", "within_7d_christmas", "within_7d_new_year", "is_thanksgiving", "is_christmas", "is_new_year", "holiday_season"]].copy()
    d = d.rename(columns={"target_value": "actual"})
    d["model"] = model_id
    d["prediction"] = prediction
    d["model_fit_date"] = fit_date
    d["train_cutoff_date"] = pd.Timestamp(training["train_cutoff_date"])
    d["training_rows"] = training["training_rows"]
    d["prediction_status"] = "predicted"
    return d
