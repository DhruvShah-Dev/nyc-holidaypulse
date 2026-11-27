"""Freeze Phase 13 decisions before reading 2026 outcome values."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/forecasts/evaluation_2026/v1"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    policy_file = ROOT / "data/forecasts/advanced/champion_model_policy.json"
    baseline_file = ROOT / "data/forecasts/baselines/selected_benchmarks.json"
    target_file = ROOT / "data/processed/v2026/canonical_daily_targets.parquet"
    choices = json.loads(policy_file.read_text(encoding="utf-8"))["choices"]
    artifacts = {p.name: digest(p) for p in sorted((ROOT / "models/advanced").glob("*.joblib"))}
    policy = {
        "version": "phase13-v1", "planning_date_ny": "2026-11-27",
        "experiment_label": "2026 out-of-time historical simulation using currently captured source vintages and explicit availability assumptions.",
        "series": sorted({c["series_id"] for c in choices}),
        "period": {"airport": ["2026-01-01", "2026-09-30"], "station": ["2026-01-01", "2026-11-19"]},
        "eligible_target": "canonical label_eligible=true; positive finite observed_demand; complete source-specific coverage; scored only after captured November 27 evidence; no missing-hour, ambiguous DST, or TLC October keys",
        "horizons": [1, 2, 3, 4, 5, 6, 7], "primary_horizon": 7,
        "origin": "00:00 America/New_York; target = origin civil date + horizon - 1; origin >= 2026-01-01 and target <= 2026-11-19",
        "protocols": {"recent_data": "D+1 assumed complete local observation; hypothetical timely feed", "publication_aware": "TLC latest required month end +150 calendar days; MTA D+28; assumed release, current captured vintage"},
        "track_a": "Phase 6 selected policy, saved January 1 2025 station estimators and deterministic chosen baselines; no retraining or reselection",
        "track_b": "separate hypothetical January 1 2026 refit with frozen choices, hyperparameters and feature groups; block if reconstruction cannot certify training labels and schema",
        "model_fit_dates": {"track_a": "2025-01-01", "track_b": "2026-01-01 hypothetical"},
        "training_caps": {"track_a": "2024-12-31", "track_b": "2025-12-31"},
        "comparators": ["frozen_selected_benchmark", "B0_last_available", "B1_same_weekday", "B2_weekday_median", "B3_prior_year_reference", "B4_calendar_ridge"],
        "exclusion": "predeclared missing/partial/ambiguous label, absent prediction, preflight non-feasible, source reference unavailable; never error-based",
        "metrics": ["WAPE", "MAE", "RMSE", "bias", "prediction_coverage", "eligible_n", "preflight_rejected_n"],
        "aggregation": "separate airport/station units; sum absolute errors / sum actual for WAPE; one horizon-7 prediction per series/date/protocol for primary; complete horizon grid diagnostic; paired exact forecast keys for comparisons; week-block resampling for uncertainty",
        "issue_feasibility": "call Phase 12 preflight on each row in historical_simulation mode; only issue_feasible rows enter headline accuracy; physically captured source date retained separately from assumed publication date",
        "intervals": "only inherited Phase 8 v2 U1 if artifact and residual lineage compatible and preflight feasible; otherwise unavailable",
        "frozen_inputs_sha256": {"champion_policy": digest(policy_file), "baseline_policy": digest(baseline_file), "canonical_2026_targets": digest(target_file), "feature_availability_policy": digest(ROOT / "config/feature_availability_policy.json"), "model_artifacts": artifacts},
    }
    path = OUT / "evaluation_policy.json"
    payload = (json.dumps(policy, indent=2, sort_keys=True) + "\n").encode()
    if path.exists() and path.read_bytes() != payload:
        raise RuntimeError("Frozen evaluation policy differs; use a new version")
    path.write_bytes(payload)
    sha = digest(path)
    checksum = OUT / "evaluation_policy.sha256"
    if checksum.exists() and checksum.read_text().strip() != sha:
        raise RuntimeError("Policy checksum differs")
    checksum.write_text(sha + "\n", encoding="ascii")
    print(sha)


if __name__ == "__main__":
    main()
