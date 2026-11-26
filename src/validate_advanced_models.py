"""Structural, chronology, metric, and source-policy checks for Phase 6."""
from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd

from backtest_advanced import baseline_rows, metric, select_policy
from train_advanced_models import KEY, MODEL_DIR, OUT, eligible_training, label_availability, load_features

SERIES = {"jfk_pickup", "jfk_dropoff", "lga_pickup", "lga_dropoff", "mta_225", "mta_607", "mta_610", "mta_611"}


def run() -> dict:
    policy = json.loads((OUT / "champion_model_policy.json").read_text(encoding="utf-8"))
    assert policy == select_policy(), "Champion policy must reproduce from 2024 only"
    assert len(policy["choices"]) == 16
    validation = pd.read_parquet(OUT / "advanced_validation_predictions.parquet")
    test = pd.read_parquet(OUT / "advanced_test_predictions.parquet")
    comparison = pd.read_parquet(OUT / "selected_comparison_predictions.parquet")
    assert set(validation.series_id) == SERIES and set(comparison.series_id) == SERIES
    assert set(validation.protocol) == {"recent_data", "publication_aware"}
    assert set(comparison.protocol) == {"recent_data", "publication_aware"}
    assert not validation.duplicated(KEY + ["model"]).any()
    assert not test.duplicated(KEY + ["model"]).any()
    assert not comparison.duplicated(KEY + ["target_split", "comparison_type"]).any()
    for frame in (validation, test, comparison):
        assert frame.horizon.between(1, 7).all()
        assert (frame.target_date - frame.forecast_origin).dt.days.eq(frame.horizon - 1).all()
        assert np.isfinite(frame.prediction).all() and frame.prediction.ge(0).all()
        assert frame.label_eligible.all()
    assert validation.target_split.eq("validation").all() and validation.target_date.dt.year.eq(2024).all()
    assert test.target_split.eq("test").all() and test.target_date.dt.year.eq(2025).all()
    assert validation.model_fit_date.eq(pd.Timestamp("2024-01-01")).all()
    assert test.model_fit_date.eq(pd.Timestamp("2025-01-01")).all()
    assert validation.train_cutoff_date.le(pd.Timestamp("2023-12-31")).all()
    assert test.train_cutoff_date.le(pd.Timestamp("2024-12-31")).all()
    for protocol in ("recent_data", "publication_aware"):
        f = load_features(protocol)
        availability = label_availability(protocol)
        for fit_date, cap in ((pd.Timestamp("2024-01-01"), pd.Timestamp("2023-12-31")), (pd.Timestamp("2025-01-01"), pd.Timestamp("2024-12-31"))):
            train = eligible_training(f, protocol, fit_date, cap, availability)
            assert train.label_available_on.le(fit_date).all()
            assert train.forecast_origin.lt(fit_date).all()
            assert train.target_date.le(cap).all()
            assert train.coverage_status.ne("partial").all()
    # Every selected 2025 comparison is on precisely the original baseline grid.
    original = baseline_rows("test")[KEY].sort_values(KEY).reset_index(drop=True)
    for kind in ("frozen_baseline", "selected_champion"):
        actual = comparison.loc[comparison.target_split.eq("test") & comparison.comparison_type.eq(kind), KEY].sort_values(KEY).reset_index(drop=True)
        assert original.equals(actual)
    a = comparison.loc[comparison.protocol.eq("recent_data"), ["series_id", "forecast_origin", "horizon", "target_date", "target_split", "comparison_type", "actual"]]
    b = comparison.loc[comparison.protocol.eq("publication_aware"), ["series_id", "forecast_origin", "horizon", "target_date", "target_split", "comparison_type", "actual"]]
    matched = a.merge(b, on=["series_id", "forecast_origin", "horizon", "target_date", "target_split", "comparison_type"], validate="one_to_one")
    assert len(matched) == len(a) == len(b) and np.array_equal(matched.actual_x, matched.actual_y)
    metrics = pd.read_csv(OUT / "model_comparison.csv")
    for row in metrics.itertuples():
        g = comparison.loc[comparison.target_split.eq(row.target_split) & comparison.protocol.eq(row.protocol) & comparison.series_id.eq(row.series_id) & comparison.comparison_type.eq(row.comparison_type)]
        m = metric(g.actual.to_numpy(dtype=float), g.prediction.to_numpy(dtype=float))
        assert abs(m["wape"] - row.wape) < 1e-12 and abs(m["mae"] - row.mae) < 1e-9
        assert m["coverage"] == row.coverage == 1.0
    ablation = pd.read_csv(OUT / "feature_ablation_results.csv")
    for (_, _), g in ablation.groupby(["protocol", "source_category"]):
        assert set(g.ablation) == {"A0", "A1", "A2", "A3", "A4"}
        assert g.n.nunique() == 1
    artifacts = json.loads((OUT / "model_training_metadata.json").read_text(encoding="utf-8"))["model_artifacts"]
    assert artifacts and all((MODEL_DIR.parents[1] / path).exists() for path in artifacts)
    for path in artifacts:
        artifact = joblib.load(MODEL_DIR.parents[1] / path)
        meta = artifact["metadata"]
        assert meta["fit_date"] == "2025-01-01"
        assert meta["train_cutoff_date"] <= "2024-12-31"
        assert meta["latest_label_available_on"] <= "2025-01-01"
        assert meta["features"] and meta["scales"] and meta["training_rows"] > 0
    # Reconciliation references are audit tolerances, never model inputs.
    expected_a = {"jfk_pickup": .110, "jfk_dropoff": .090, "lga_pickup": .088, "lga_dropoff": .100, "mta_225": .091, "mta_607": .063, "mta_610": .081, "mta_611": .056}
    expected_b = {"jfk_pickup": .082, "jfk_dropoff": .090, "lga_pickup": .088, "lga_dropoff": .100, "mta_225": .101, "mta_607": .075, "mta_610": .102, "mta_611": .071}
    for protocol, expected in (("recent_data", expected_a), ("publication_aware", expected_b)):
        for series, rounded in expected.items():
            row = metrics.loc[metrics.target_split.eq("test") & metrics.protocol.eq(protocol) & metrics.series_id.eq(series) & metrics.comparison_type.eq("frozen_baseline")].iloc[0]
            assert abs(row.wape - rounded) < .001
    return {"result": "PASS", "validation_predictions": len(validation), "advanced_test_predictions": len(test), "matched_comparison_rows": len(comparison), "model_artifacts": len(artifacts), "checks": "series, protocols, keys, horizons, finite nonnegative predictions, fitting cutoffs, source release, partial labels, frozen policy, matched baselines/protocols, metric and ablation reconciliation"}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
