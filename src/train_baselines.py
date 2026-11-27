"""Simple calendar Ridge baseline, fitted only on labels available by fit date."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from build_forecast_features import available_on, calendar_features, policy_config

MODEL_ID = "B4_calendar_ridge"
MIN_TRAIN_DAYS = 90
ALPHA = 10.0  # Fixed before validation/test inspection; no search in Phase 5.
CATEGORICAL = ["day_of_week", "month"]
NUMERIC = ["annual_sin", "annual_cos", "trend_days", "is_weekend", "holiday_season", "is_thanksgiving", "is_christmas_eve", "is_christmas", "is_new_year_eve", "is_new_year", "within_7d_thanksgiving", "within_7d_christmas", "within_7d_new_year", "day_before_thanksgiving", "day_after_thanksgiving", "day_before_christmas", "day_after_christmas", "day_before_new_year", "day_after_new_year"]


def design(calendar: pd.DataFrame) -> pd.DataFrame:
    x = calendar[CATEGORICAL + [c for c in NUMERIC if c != "trend_days"]].copy()
    x["trend_days"] = (pd.to_datetime(calendar.target_date) - pd.Timestamp("2022-01-01")).dt.days
    return x[CATEGORICAL + NUMERIC].astype(float)


def fit_calendar_ridge(series: pd.DataFrame, protocol: str, fit_date: pd.Timestamp, target_split: str, policy: dict | None = None, training_cap: pd.Timestamp | None = None):
    policy = policy or policy_config()
    cap = training_cap if training_cap is not None else (pd.Timestamp("2023-12-31") if target_split == "validation" else pd.Timestamp("2024-12-31"))
    rows = series.copy()
    rows["available_on"] = rows.apply(available_on,axis=1,args=(protocol,policy))
    rows = rows.loc[(rows.service_date.le(cap)) & (rows.available_on.le(fit_date)) & (rows.coverage_status.ne("partial"))].copy()
    if len(rows) < MIN_TRAIN_DAYS:
        return None, {"fit_date":fit_date,"train_cutoff":pd.NaT,"training_rows":len(rows)}
    calendar = calendar_features().rename(columns={"target_date":"service_date"})
    train = rows.merge(calendar,on="service_date",validate="one_to_one").rename(columns={"service_date":"target_date"})
    x = design(train)
    y = np.log1p(train.target_value.to_numpy(dtype=float))
    preprocessor = ColumnTransformer([
        ("categorical",OneHotEncoder(categories=[list(range(7)),list(range(1,13))],handle_unknown="ignore"),CATEGORICAL),
        ("numeric",StandardScaler(),NUMERIC),
    ])
    model = Pipeline([("preprocess",preprocessor),("ridge",Ridge(alpha=ALPHA))])
    model.fit(x,y)
    return model, {"fit_date":fit_date,"train_cutoff":rows.service_date.max(),"training_rows":len(rows)}


def predict_calendar_ridge(model, frame: pd.DataFrame) -> tuple[np.ndarray,np.ndarray]:
    raw = np.expm1(model.predict(design(frame)))
    clipped = raw < 0
    return np.maximum(raw,0.0),clipped
