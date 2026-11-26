"""Build deterministic static Phase 9 browser snapshots from the Phase 8 reporting layer."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "reporting"
OUT = ROOT / "dashboards" / "app" / "public" / "data"
KEY = ["protocol", "series_id", "forecast_origin", "horizon", "target_date"]


def records(frame: pd.DataFrame) -> list[dict]:
    frame = frame.copy()
    for col in frame:
        if pd.api.types.is_datetime64_any_dtype(frame[col]):
            frame[col] = frame[col].dt.strftime("%Y-%m-%d")
    return json.loads(frame.to_json(orient="records", date_format="iso"))


def save(name: str, value: object) -> dict:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    (OUT / name).write_bytes(raw)
    count = len(value) if isinstance(value, list) else len(value["rows"]) if isinstance(value, dict) and "rows" in value else None
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "rows": count}


def packed(frame: pd.DataFrame) -> dict:
    rows = records(frame)
    return {"columns": list(frame.columns), "rows": [[r[c] for c in frame.columns] for r in rows]}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    names = ["dim_series", "fact_historical_demand", "fact_historical_forecasts", "fact_forecast_uncertainty", "fact_planning_indicators", "holiday_forecast_analysis"]
    tables = {n: pd.read_parquet(SOURCE / f"{n}.parquet") for n in names}
    expected = {"dim_series": 8, "fact_historical_demand": 11688, "fact_historical_forecasts": 50848, "fact_forecast_uncertainty": 50848, "fact_planning_indicators": 50848, "holiday_forecast_analysis": 19376}
    assert {n: len(tables[n]) for n in expected} == expected
    forecast = tables["fact_historical_forecasts"]
    assert not forecast.duplicated(KEY).any()
    unc = tables["fact_forecast_uncertainty"][KEY + ["interval_availability_status", "lower_80", "upper_80", "lower_90", "upper_90"]]
    plan = tables["fact_planning_indicators"][KEY + ["forecast_demand_index", "demand_tier", "review_flag", "review_status", "actual_above_reference_p75"]]
    assert not unc.duplicated(KEY).any() and not plan.duplicated(KEY).any()
    # Browser presentation fields only; complete lineage stays in reporting Parquet.
    selected = KEY + ["target_split", "source_category", "actual", "prediction", "selected_model", "point_issue_feasible", "coverage_status", "forecast_error"]
    joined = forecast[selected].merge(unc, on=KEY, validate="one_to_one").merge(plan, on=KEY, validate="one_to_one")
    assert len(joined) == 50848
    test = joined[joined.target_split.eq("test")]
    assert len(test) == 40544 and int((~test.point_issue_feasible).sum()) == 147
    assert int(test.lower_90.isna().sum()) == 336
    historical = tables["fact_historical_demand"][["series_id", "target_date", "actual_demand", "coverage_status"]]
    holidays = tables["holiday_forecast_analysis"][KEY + ["holiday", "season_year", "relative_day", "holiday_date", "complete_window", "evaluated_test_window_complete"]]
    assert len(holidays) == 19376
    source_meta = json.loads((SOURCE / "reporting_metadata.json").read_text())
    artifacts = {}
    artifacts["forecasts.json"] = save("forecasts.json", packed(joined.sort_values(KEY)))
    artifacts["historical.json"] = save("historical.json", packed(historical.sort_values(["series_id", "target_date"])))
    artifacts["holidays.json"] = save("holidays.json", packed(holidays.sort_values(KEY + ["holiday"])))
    artifacts["series.json"] = save("series.json", records(tables["dim_series"].sort_values("series_id")))
    comparison = pd.read_parquet(ROOT / "data" / "forecasts" / "advanced" / "selected_comparison_predictions.parquet")
    eligibility = forecast[KEY + ["point_issue_feasible"]]
    comparison = comparison.merge(eligibility, on=KEY, how="inner", validate="many_to_one")
    comparison = comparison[comparison.point_issue_feasible & comparison.label_eligible & comparison.prediction.notna() & comparison.actual.notna()]
    comparison = comparison.assign(absolute_error=(comparison.actual-comparison.prediction).abs())
    baseline = comparison.groupby(["target_split", "protocol", "series_id", "source_category", "horizon", "comparison_type"], as_index=False).agg(rows=("actual", "size"), absolute_error_sum=("absolute_error", "sum"), actual_sum=("actual", "sum"))
    artifacts["baseline_comparison.json"] = save("baseline_comparison.json", records(baseline.sort_values(["target_split", "protocol", "series_id", "horizon", "comparison_type"])))
    # Do not expose local source paths. Hashes and policy identifiers preserve provenance.
    meta = {"scope": "historical retrospective only", "interval_policy_version": source_meta["interval_policy_version"], "interval_policy_sha256": source_meta["interval_policy_sha256"], "champion_sha256": source_meta["frozen_champion_sha256"], "source_row_counts": source_meta["row_counts"], "export_row_counts": {"forecasts": len(joined), "test_forecasts": len(test), "issue_infeasible_test": 147, "missing_test_intervals": 336, "historical": len(historical), "holidays": len(holidays), "baseline_comparison": len(baseline)}, "artifacts": artifacts}
    save("metadata.json", meta)
    # Volatile build record is kept outside the byte-stable payload.
    (OUT / "build_info.json").write_text(json.dumps({"generated_at_utc": datetime.now(timezone.utc).isoformat()}, indent=2) + "\n")
    print(json.dumps(meta["export_row_counts"], indent=2))


if __name__ == "__main__":
    main()
