import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/forecasts/evaluation_2026/v1"
PUBLIC = ROOT / "dashboards/app/public/data"


@pytest.mark.skipif(not (SOURCE / "historical_simulation_predictions.parquet").exists(), reason="Frozen Phase 13 source unavailable")
def test_exact_frozen_selected_forecasts_and_metrics():
    checks = json.loads((SOURCE / "validation_checks.json").read_text())
    source = SOURCE / "historical_simulation_predictions.parquet"
    assert hashlib.sha256(source.read_bytes()).hexdigest() == checks["prediction_rows_sha256"]
    frame = pd.read_parquet(source)
    selected = frame.loc[frame.is_selected]
    assert selected.track.eq("A_frozen_policy").all()
    for h in range(1, 8):
        asset = json.loads((PUBLIC / f"phase16_2026_h{h}.json").read_text())
        assert asset["lineage"]["predictions_sha256"] == checks["prediction_rows_sha256"]
        rows = pd.DataFrame(asset["rows"], columns=asset["columns"])
        frozen = selected.loc[selected.horizon.eq(h)]
        assert len(rows) == len(frozen)
        keys = ["protocol", "series_id", "forecast_origin", "horizon", "target_date"]
        assert not rows.duplicated(keys).any()
        joined = rows.merge(frozen.assign(target_date=frozen.target_date.dt.strftime("%Y-%m-%d"), forecast_origin=frozen.forecast_origin.dt.strftime("%Y-%m-%d"))[keys + ["actual", "prediction", "label_eligible", "eval_status", "model"]], on=keys, how="outer", suffixes=("_export", "_frozen"), indicator=True, validate="one_to_one")
        assert joined._merge.eq("both").all()
        for field in ("actual", "prediction", "label_eligible", "eval_status", "model"):
            assert (joined[f"{field}_export"].fillna("missing") == joined[f"{field}_frozen"].fillna("missing")).all()
        scored = rows.loc[rows.eval_status.eq("scored")]
        original = frozen.loc[frozen.eval_status.eq("scored")]
        assert len(scored) == len(original)
        assert sorted(scored.actual.tolist()) == sorted(original.actual.tolist())
        assert sorted(scored.prediction.tolist()) == sorted(original.prediction.tolist())
        assert not set(asset["columns"]) & {"lower_80", "upper_80", "lower_90", "upper_90", "prospective"}
        if h == 7:
            assert len(scored) == checks["selected_h7_scored"]
            by = scored.assign(family=scored.series_id.str.startswith("mta_").map({True:"subway",False:"airport"}))
            actual = {(p,f):round(100 * (g.prediction-g.actual).abs().sum()/g.actual.sum(),2) for (p,f),g in by.groupby(["protocol","family"])}
            assert actual == {("recent_data","airport"):15.25,("recent_data","subway"):8.68,("publication_aware","airport"):18.82,("publication_aware","subway"):9.07}


def test_holiday_reference_and_window_completeness():
    asset = json.loads((PUBLIC / "phase16_holidays.json").read_text())
    history_path = PUBLIC / "historical.json"
    assert asset["lineage"]["historical_sha256"] == hashlib.sha256(history_path.read_bytes()).hexdigest()
    rows = pd.DataFrame(asset["rows"], columns=asset["columns"])
    assert len(rows) == 8 * 3 * 4 * 15
    assert not rows.duplicated(["holiday", "year", "series_id", "date"]).any()
    for _, group in rows.groupby(["holiday", "year", "series_id"]):
        assert group.relative_day.tolist() == list(range(-7,8))
        assert group.complete_window.nunique() == 1
        assert bool(group.complete_window.iloc[0]) == bool(group.actual.notna().all())
        ref = group.reference_median.iloc[0]
        if pd.notna(ref):
            assert group.reference_n.iloc[0] == 8
            assert (group.loc[group.actual.notna(), "index"] - 100*group.loc[group.actual.notna(), "actual"]/ref).abs().max() < 1e-8
