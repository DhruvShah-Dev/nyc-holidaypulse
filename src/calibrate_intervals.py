"""Freeze source-available residual intervals before reading 2025 outcomes."""
from __future__ import annotations

import hashlib
import json
from math import ceil
from pathlib import Path

import numpy as np
import pandas as pd

from build_forecast_features import ROOT, available_on, load_targets, policy_config

OUT = ROOT / "data" / "forecasts" / "reliability"
ADV = ROOT / "data" / "forecasts" / "advanced"
POLICY = OUT / "calibration_policy.json"
KEY = ["protocol", "series_id", "forecast_origin", "horizon", "target_date"]
NOMINAL = (0.8, 0.9)
MIN_ROWS = 100
MIN_DATES = 20


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def champion_rows(split: str) -> pd.DataFrame:
    d = pd.read_parquet(ADV / "selected_comparison_predictions.parquet")
    d = d.loc[d.target_split.eq(split) & d.comparison_type.eq("selected_champion")].copy()
    if d.duplicated(KEY).any() or not d.label_eligible.all():
        raise ValueError("Invalid frozen champion grid")
    return d


def source_available_labels(protocol: str) -> pd.DataFrame:
    t = load_targets()
    cfg = policy_config()
    t["label_available_on"] = t.apply(available_on, axis=1, args=(protocol, cfg))
    return t.rename(columns={"service_date": "target_date"})[["series_id", "target_date", "label_available_on", "coverage_status"]]


def historical_scales(protocol: str) -> dict[str, float]:
    """Fixed 2022–23 scale using labels actually available at 2024-01-01."""
    t = load_targets().rename(columns={"service_date": "target_date"})
    t = t.merge(source_available_labels(protocol)[["series_id", "target_date", "label_available_on"]], on=["series_id", "target_date"], validate="one_to_one")
    eligible = t.loc[t.target_date.le("2023-12-31") & t.label_available_on.le("2024-01-01") & t.coverage_status.ne("partial")]
    scales = eligible.groupby("series_id").target_value.median().to_dict()
    if len(scales) != 8 or any(not np.isfinite(v) or v <= 0 for v in scales.values()):
        raise ValueError("Invalid historical scale")
    return {k: float(v) for k, v in scales.items()}


def calibration_rows(validation: pd.DataFrame, protocol: str, start: str, end: str, cutoff: str) -> pd.DataFrame:
    d = validation.loc[validation.protocol.eq(protocol)].copy()
    d = d.merge(source_available_labels(protocol), on=["series_id", "target_date"], how="left", validate="many_to_one", suffixes=("", "_source"))
    d = d.loc[d.target_date.between(start, end) & d.label_available_on.le(cutoff) & d.coverage_status_source.ne("partial") & d.prediction.notna() & d.actual.notna() & d.label_eligible].copy()
    if d.empty or d.label_available_on.gt(cutoff).any():
        raise ValueError("Empty or future calibration data")
    d["absolute_residual"] = (d.actual - d.prediction).abs()
    d["family"] = np.where(d.series_id.str.startswith("mta_"), "station", "airport")
    d["scale"] = d.series_id.map(historical_scales(protocol))
    d["normalized_residual"] = d.absolute_residual / d.scale
    return d


def quantile(values: np.ndarray, nominal: float) -> float:
    v = np.sort(np.asarray(values, dtype=float))
    if len(v) == 0 or not np.isfinite(v).all():
        raise ValueError("Empty or invalid residuals")
    index = min(len(v) - 1, max(0, ceil((len(v) + 1) * nominal) - 1))
    return float(v[index])


def quantile_records(rows: pd.DataFrame, cutoff: str, end: str) -> list[dict]:
    records = []
    for method, fields, residual in (("U0_series_absolute", ["protocol", "series_id"], "absolute_residual"), ("U1_series_horizon", ["protocol", "series_id", "horizon"], "absolute_residual"), ("U2_family_horizon_scaled", ["protocol", "family", "horizon"], "normalized_residual")):
        for key, g in rows.groupby(fields, sort=True):
            key = key if isinstance(key, tuple) else (key,)
            base = {field: int(value) if isinstance(value, np.integer) else value for field, value in zip(fields, key)}
            n_dates = int(g.target_date.nunique())
            for nominal in NOMINAL:
                records.append({**base, "method": method, "nominal": nominal, "quantile": quantile(g[residual].to_numpy(), nominal), "sample_rows": len(g), "sample_target_dates": n_dates, "eligible": len(g) >= MIN_ROWS and n_dates >= MIN_DATES, "calibration_cutoff": cutoff, "calibration_end": end, "latest_label_available_on": str(g.label_available_on.max().date())})
    return records


def build_policy(validation: pd.DataFrame) -> dict:
    phases = {
        "diagnostic_2024": {"start": "2024-01-01", "end": "2024-04-30", "cutoff": "2024-10-01", "assessment": "2024-10-01 through 2024-12-31"},
        "locked_2025": {"start": "2024-01-01", "end": "2024-12-31", "cutoff": "2025-01-01", "assessment": "2025-01-01 through 2025-12-31"},
    }
    scales = {}
    for phase, cfg in phases.items():
        frames = [calibration_rows(validation, p, cfg["start"], cfg["end"], cfg["cutoff"]) for p in ("recent_data", "publication_aware")]
        d = pd.concat(frames, ignore_index=True)
        cfg["source_available_residual_rows"] = len(d)
        cfg["source_available_target_dates_by_protocol"] = {p: int(x.target_date.nunique()) for p, x in d.groupby("protocol")}
        cfg["quantiles"] = quantile_records(d, cfg["cutoff"], cfg["end"])
        scales[phase] = {p: historical_scales(p) for p in ("recent_data", "publication_aware")}
    return {"frozen_before_test_evaluation": True, "primary_method": "U1_series_horizon", "fallback_order": ["U1_series_horizon", "U0_series_absolute", "U2_family_horizon_scaled"], "nominal_coverages": list(NOMINAL), "minimum_sample_rows": MIN_ROWS, "minimum_distinct_target_dates": MIN_DATES, "quantile_formula": "sorted absolute residual at zero-based ceil((n+1)*nominal)-1, capped at n-1", "interval_formula": "[max(0, prediction-q), prediction+q]; U2 q multiplied by 2022-23 eligible series median", "threshold_context": "weekday x holiday_season; fallback weekday; fixed training-only labels available at 2025-01-01", "source_policy": policy_config(), "model_policy_sha256": sha256(ADV / "champion_model_policy.json"), "baseline_policy_sha256": sha256(ROOT / "data/forecasts/baselines/selected_benchmarks.json"), "phases": phases, "historical_scales": scales, "caveat": "2024 residuals reuse the model-selection year; temporal dependence and model refitting preclude guaranteed conformal coverage"}


def apply_policy(frame: pd.DataFrame, policy: dict, phase: str) -> pd.DataFrame:
    q = pd.DataFrame(policy["phases"][phase]["quantiles"])
    out = frame.copy()
    out["family"] = np.where(out.series_id.str.startswith("mta_"), "station", "airport")
    out["calibration_method"] = pd.NA
    out["calibration_cutoff"] = pd.Timestamp(policy["phases"][phase]["cutoff"])
    out["calibration_sample_rows"] = pd.NA
    out["calibration_sample_target_dates"] = pd.NA
    out["interval_availability_status"] = "insufficient_calibration"
    out["lower_80"] = np.nan
    out["upper_80"] = np.nan
    out["lower_90"] = np.nan
    out["upper_90"] = np.nan
    out["lower_clipped_80"] = False
    out["lower_clipped_90"] = False
    for protocol, series, horizon in out[["protocol", "series_id", "horizon"]].drop_duplicates().itertuples(index=False, name=None):
        mask = out.protocol.eq(protocol) & out.series_id.eq(series) & out.horizon.eq(horizon)
        family = "station" if series.startswith("mta_") else "airport"
        selected = None
        for method in policy["fallback_order"]:
            candidate = q.loc[q.method.eq(method) & q.protocol.eq(protocol) & q.eligible]
            if method == "U0_series_absolute":
                candidate = candidate.loc[candidate.series_id.eq(series)]
            elif method == "U1_series_horizon":
                candidate = candidate.loc[candidate.series_id.eq(series) & candidate.horizon.eq(horizon)]
            else:
                candidate = candidate.loc[candidate.family.eq(family) & candidate.horizon.eq(horizon)]
            if set(candidate.nominal) == set(NOMINAL):
                selected = candidate.set_index("nominal")
                break
        if selected is None:
            continue
        out.loc[mask, "calibration_method"] = method
        out.loc[mask, "calibration_sample_rows"] = int(selected.sample_rows.iloc[0])
        out.loc[mask, "calibration_sample_target_dates"] = int(selected.sample_target_dates.iloc[0])
        out.loc[mask, "interval_availability_status"] = "available"
        scale = policy["historical_scales"][phase][protocol][series] if method == "U2_family_horizon_scaled" else 1.0
        for nominal, suffix in ((0.8, "80"), (0.9, "90")):
            width = float(selected.loc[nominal, "quantile"]) * scale
            raw_lower = out.loc[mask, "prediction"] - width
            out.loc[mask, f"lower_clipped_{suffix}"] = raw_lower.lt(0).to_numpy()
            out.loc[mask, f"lower_{suffix}"] = raw_lower.clip(lower=0).to_numpy()
            out.loc[mask, f"upper_{suffix}"] = (out.loc[mask, "prediction"] + width).to_numpy()
    premature = out.forecast_origin.lt(out.calibration_cutoff)
    out.loc[premature, ["lower_80", "upper_80", "lower_90", "upper_90"]] = np.nan
    out.loc[premature, "interval_availability_status"] = "calibration_not_yet_available_at_issue"
    out.loc[premature, "calibration_method"] = pd.NA
    out.loc[premature, ["calibration_sample_rows", "calibration_sample_target_dates"]] = pd.NA
    out.loc[premature, ["lower_clipped_80", "lower_clipped_90"]] = False
    return out


def run() -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    validation = champion_rows("validation")
    policy = build_policy(validation)
    # Freeze every quantile and fallback before any 2025 point or outcome is loaded.
    POLICY.write_text(json.dumps(policy, indent=2), encoding="utf-8")
    diagnostic = validation.loc[validation.target_date.between("2024-10-01", "2024-12-31")].copy()
    diagnostic["interval_phase"] = "diagnostic_2024"
    diagnostic = apply_policy(diagnostic, policy, "diagnostic_2024")
    test = champion_rows("test")
    test["interval_phase"] = "locked_2025"
    test = apply_policy(test, policy, "locked_2025")
    intervals = pd.concat([diagnostic, test], ignore_index=True)
    intervals.to_parquet(OUT / "forecast_intervals.parquet", index=False)
    meta = {"policy_sha256": sha256(POLICY), "champion_policy_sha256": policy["model_policy_sha256"], "baseline_policy_sha256": policy["baseline_policy_sha256"], "diagnostic_rows": len(diagnostic), "locked_test_rows": len(test), "interval_rows": len(intervals), "test_point_predictions_modified": False}
    (OUT / "reliability_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
