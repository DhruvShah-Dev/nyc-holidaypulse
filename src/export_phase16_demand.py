"""Build compact public demand views from frozen Phase 13 and validated history.

Run: python src/export_phase16_demand.py
"""
from __future__ import annotations

import calendar
import hashlib
import json
from datetime import date, timedelta
from pathlib import Path
from statistics import median

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/forecasts/evaluation_2026/v1"
PUBLIC = ROOT / "dashboards/app/public/data"
FORECAST_COLUMNS = ["protocol", "series_id", "target_date", "forecast_origin", "horizon", "actual", "prediction", "label_eligible", "eval_status", "quality_flag", "coverage_status", "model"]
HOLIDAY_COLUMNS = ["holiday", "year", "series_id", "date", "relative_day", "actual", "reference_median", "reference_n", "index", "complete_window"]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(name: str, columns: list[str], rows: list[list], lineage: dict) -> None:
    path = PUBLIC / name
    path.write_text(json.dumps({"version": "phase16-v1", "lineage": lineage, "columns": columns, "rows": rows}, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"{name}: {len(rows)} rows, {path.stat().st_size} bytes")


def holiday_date(kind: str, year: int) -> date:
    if kind == "thanksgiving":
        first = date(year, 11, 1)
        return first + timedelta(days=(3 - first.weekday()) % 7 + 21)
    return date(year, 12, 25) if kind == "christmas" else date(year, 1, 1)


def main() -> None:
    checks = json.loads((SOURCE / "validation_checks.json").read_text())
    predictions = SOURCE / "historical_simulation_predictions.parquet"
    policy = SOURCE / "evaluation_policy.json"
    assert digest(predictions) == checks["prediction_rows_sha256"]
    assert digest(policy) == checks["policy_sha256"]
    frozen = pd.read_parquet(predictions)
    selected = frozen.loc[frozen.is_selected].copy()
    assert selected.track.eq("A_frozen_policy").all()
    keys = ["protocol", "series_id", "forecast_origin", "horizon", "target_date"]
    assert not selected.duplicated(keys).any()
    assert selected.loc[selected.eval_status.eq("scored"), ["actual", "prediction"]].notna().all().all()
    selected["target_date"] = selected.target_date.dt.strftime("%Y-%m-%d")
    selected["forecast_origin"] = selected.forecast_origin.dt.strftime("%Y-%m-%d")
    lineage = {"source": str(predictions.relative_to(ROOT)).replace("\\", "/"), "predictions_sha256": checks["prediction_rows_sha256"], "policy_sha256": checks["policy_sha256"], "selection": "is_selected and track=A_frozen_policy; scored rows only for metrics"}
    for horizon in range(1, 8):
        part = selected.loc[selected.horizon.eq(horizon)].sort_values(keys)
        rows = [[None if pd.isna(v) else v.item() if hasattr(v, "item") else v for v in record] for record in part[FORECAST_COLUMNS].itertuples(index=False, name=None)]
        write(f"phase16_2026_h{horizon}.json", FORECAST_COLUMNS, rows, lineage)

    source = PUBLIC / "historical.json"
    historical = json.loads(source.read_text(encoding="utf-8"))
    history = pd.DataFrame(historical["rows"], columns=historical["columns"])
    history["valid"] = history.coverage_status.isin(["complete", "complete_daily_aggregate"]) & history.actual_demand.notna()
    observations = {(r.series_id, date.fromisoformat(r.target_date)): float(r.actual_demand) for r in history.itertuples() if r.valid}
    rows = []
    for series_id in sorted(history.series_id.unique()):
        for kind in ("thanksgiving", "christmas", "new_year"):
            for year in range(2022, 2026):
                holiday = holiday_date(kind, year)
                reference = [observations[(series_id, holiday - timedelta(days=weeks * 7))] for weeks in range(2, 10) if (series_id, holiday - timedelta(days=weeks * 7)) in observations]
                baseline = median(reference) if len(reference) == 8 else None
                complete = all((series_id, holiday + timedelta(days=offset)) in observations for offset in range(-7, 8))
                for offset in range(-7, 8):
                    day = holiday + timedelta(days=offset)
                    actual = observations.get((series_id, day))
                    index = 100 * actual / baseline if actual is not None and baseline and baseline > 0 else None
                    rows.append([kind, year, series_id, day.isoformat(), offset, actual, baseline, len(reference), index, complete])
    write("phase16_holidays.json", HOLIDAY_COLUMNS, rows, {"source": "dashboards/app/public/data/historical.json", "historical_sha256": digest(source), "reference": "median of 8 complete same-weekday observations 2–9 weeks before holiday", "index": "100 × actual / reference_median"})


if __name__ == "__main__":
    main()
