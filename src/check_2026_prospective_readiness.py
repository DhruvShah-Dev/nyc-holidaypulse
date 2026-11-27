"""Read-only prospective gate dry run; emits no forecast values."""
import json
import joblib
from build_2026_forecast_features import OUT
from build_forecast_features import ROOT
from forecast_issue_preflight import legacy_model_manifest, preflight


def main():
    path = ROOT / "models/advanced/recent_data_station_M2_hist_gradient_boosting_pooled_A4_c0.joblib"
    meta = joblib.load(path)["metadata"]
    model = legacy_model_manifest(path, meta, protocol="recent_data", series="mta_607")
    prep = {**model, "artifact_id": "embedded:" + path.stem, "artifact_type": "preprocessing"}
    source = next(x for x in json.loads((ROOT / "data/validation/phase12/artifact_inventory_v1.json").read_text())["artifacts"] if x["artifact_type"] == "source_snapshot")
    result = preflight(issue_timestamp="2026-12-19T05:00:00Z", target_series="mta_607", horizons=[7], protocol="recent_data", source_snapshots=[source], model=model, preprocessing=prep, features=None, issue_mode="prospective", target_dates=["2026-12-25"])
    output = {"dry_run_only": True, "forecast_generated": False, "opportunities_horizon_7": {"christmas_day": "2026-12-19", "new_years_eve": "2026-12-25", "new_years_day": "2026-12-26"}, "status": "blocked", "sample_preflight": result, "blockers": ["legacy model and embedded preprocessing have no actual fit-completion or creation timestamps", "no current matching feature snapshot with actual issue-time source lineage", "no certified independent calibration artifact", "source quality and actual capture must be rechecked at the real issue time", "2026 TLC request_source population meaning unresolved"]}
    (OUT / "prospective_readiness.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    return output


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
