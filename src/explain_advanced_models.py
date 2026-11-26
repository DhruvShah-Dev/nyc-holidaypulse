"""Validation permutation importance for LightGBM, by target family and protocol."""
from __future__ import annotations

import json
import numpy as np
import pandas as pd

from train_advanced_models import OUT, SEARCH, design, eligible_training, fit_predict, label_availability, load_features


def run() -> dict:
    results = []
    rng = np.random.default_rng(42)
    policy = json.loads((OUT / "champion_model_policy.json").read_text(encoding="utf-8"))
    for protocol in ("recent_data", "publication_aware"):
        frame = load_features(protocol)
        train_all = eligible_training(frame, protocol, pd.Timestamp("2024-01-01"), pd.Timestamp("2023-12-31"), label_availability(protocol))
        valid_all = frame.loc[frame.target_split.eq("validation") & frame.label_eligible]
        for family, series in (("airport", sorted(s for s in frame.series_id.unique() if s.startswith(("jfk_", "lga_")))), ("station", sorted(s for s in frame.series_id.unique() if s.startswith("mta_")))):
            train = train_all.loc[train_all.series_id.isin(series)]
            valid = valid_all.loc[valid_all.series_id.isin(series)].sort_values(["target_date", "series_id", "horizon"]).iloc[::25].copy()
            selected = {x["chosen_model"] for x in policy["choices"] if x["protocol"] == protocol and x["series_id"] in series and x["selected_advanced"] and x["chosen_model"].startswith("M3_lightgbm_pooled_A4")}
            candidates = sorted(selected) if selected else ["M3_lightgbm_pooled_A4_c0"]
            for candidate in candidates:
                config_id = int(candidate.rsplit("_c", 1)[1])
                model, prediction, meta = fit_predict(train, valid, "M3_lightgbm", SEARCH["M3_lightgbm"][config_id], "A4", True, series)
                actual = valid.target_value.to_numpy(dtype=float)
                baseline_wape = np.abs(prediction - actual).sum() / np.abs(actual).sum()
                x = design(valid, "A4", True, series)
                scales = valid.series_id.map(meta["scales"]).to_numpy(dtype=float)
                for feature in x.columns:
                    permuted = x.copy()
                    permuted[feature] = rng.permutation(permuted[feature].to_numpy())
                    pred = np.maximum(model.predict(permuted) * scales, 0.0)
                    wape = np.abs(pred - actual).sum() / np.abs(actual).sum()
                    results.append({"protocol": protocol, "family": family, "candidate": candidate, "selected_in_policy": candidate in selected, "feature": feature, "validation_sample_rows": len(valid), "unpermuted_wape": baseline_wape, "permuted_wape": wape, "wape_increase": wape - baseline_wape, "seed": 42})
    table = pd.DataFrame(results).sort_values(["protocol", "family", "candidate", "wape_increase"], ascending=[True, True, True, False])
    table.to_csv(OUT / "feature_importance.csv", index=False)
    return {"rows": len(table), "method": "single seeded column permutation on chronological 2024 validation sample; associations only"}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
