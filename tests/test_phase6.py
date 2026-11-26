"""Phase 6 regression checks with controlled future-data perturbations."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from backtest_advanced import select_policy
from train_advanced_models import GROUPS, OUT, SEARCH, design, eligible_training, fit_predict, label_availability, load_features, scale_map


def test_no_label_or_audit_metadata_in_predictors():
    forbidden = {"target_value", "actual", "target_split", "coverage_status", "forecast_origin", "label_available_on"}
    assert not forbidden.intersection(set(GROUPS["A4"]))
    assert set(GROUPS) == {"A0", "A1", "A2", "A3", "A4"}


def test_future_target_perturbation_leaves_training_and_scaling_unchanged():
    frame = load_features("publication_aware")
    availability = label_availability("publication_aware")
    fit = pd.Timestamp("2024-01-01")
    cap = pd.Timestamp("2023-12-31")
    original = eligible_training(frame, "publication_aware", fit, cap, availability)
    changed = frame.copy()
    changed.loc[changed.target_date.ge("2024-01-01"), "target_value"] += 1000000
    perturbed = eligible_training(changed, "publication_aware", fit, cap, availability)
    assert original[["series_id", "target_date", "target_value"]].equals(perturbed[["series_id", "target_date", "target_value"]])
    assert scale_map(original) == scale_map(perturbed)
    assert design(original, "A4", False, []).equals(design(perturbed, "A4", False, []))


def test_unpublished_label_perturbation_excluded_from_fit():
    frame = load_features("publication_aware")
    availability = label_availability("publication_aware")
    fit = pd.Timestamp("2024-01-01")
    original = eligible_training(frame, "publication_aware", fit, pd.Timestamp("2023-12-31"), availability)
    changed = frame.copy()
    unpublished = availability.loc[availability.label_available_on.gt(fit) & availability.target_date.le("2023-12-31"), ["series_id", "target_date"]]
    index = pd.MultiIndex.from_frame(unpublished)
    mask = pd.MultiIndex.from_frame(changed[["series_id", "target_date"]]).isin(index)
    changed.loc[mask, "target_value"] += 1000000
    perturbed = eligible_training(changed, "publication_aware", fit, pd.Timestamp("2023-12-31"), availability)
    assert np.array_equal(original.target_value.to_numpy(), perturbed.target_value.to_numpy())


def test_policy_reproduces_without_test_predictions():
    frozen = json.loads((OUT / "champion_model_policy.json").read_text(encoding="utf-8"))
    assert frozen == select_policy()
    assert all(r["validation_advanced_coverage"] >= 0.95 for r in frozen["choices"])


def test_train_only_preprocessing_and_deterministic_future_perturbation():
    frame = load_features("recent_data")
    availability = label_availability("recent_data")
    train = eligible_training(frame, "recent_data", pd.Timestamp("2024-01-01"), pd.Timestamp("2023-12-31"), availability)
    train = train.loc[train.series_id.eq("mta_607")].copy()
    score = frame.loc[frame.series_id.eq("mta_607") & frame.target_split.eq("validation")].head(14).copy()
    params = SEARCH["M1_elastic_net"][0]
    model, prediction, metadata = fit_predict(train, score, "M1_elastic_net", params, "A4", False, ["mta_607"])
    x = design(train, "A4", False, ["mta_607"])
    assert model.named_steps["impute"].statistics_.shape[0] == x.shape[1]
    assert metadata["scales"]["mta_607"] == float(train.target_value.median())
    assert model.named_steps["scale"].n_samples_seen_ == len(train)
    modified = frame.copy()
    modified.loc[modified.target_date.ge("2024-01-01"), "target_value"] += 1_000_000
    train_again = eligible_training(modified, "recent_data", pd.Timestamp("2024-01-01"), pd.Timestamp("2023-12-31"), availability)
    train_again = train_again.loc[train_again.series_id.eq("mta_607")]
    _, again, _ = fit_predict(train_again, score, "M1_elastic_net", params, "A4", False, ["mta_607"])
    np.testing.assert_allclose(prediction, again, rtol=0, atol=1e-9)
