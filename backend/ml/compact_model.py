"""
Low-memory runner for the trained XGBoost classifier.

The pickled model needs ~850 MB of RAM to load, which is more than small
hosting plans allow. This stores the same trees as flat numpy arrays
(a few MB) and evaluates them without needing xgboost at runtime.

After retraining, rebuild the compact file with:
    python backend/ml/compact_model.py
"""
import os
import numpy as np

MODEL_DIR = os.path.join(os.path.dirname(__file__), "..", "ml_models")
PICKLE_PATH = os.path.join(MODEL_DIR, "xgboost_disease_classifier.pkl")
COMPACT_PATH = os.path.join(MODEL_DIR, "xgboost_compact.npz")


class CompactModel:
    """Drop-in replacement for XGBClassifier.predict_proba."""

    def __init__(self, path: str = COMPACT_PATH):
        with np.load(path) as data:
            self.feature = data["feature"]
            self.threshold = data["threshold"]
            self.left = data["left"]
            self.right = data["right"]
            self.default_left = data["default_left"]
            self.roots = data["roots"]
            self.tree_class = data["tree_class"]
            self.base_score = data["base_score"]

    def predict_proba(self, X) -> np.ndarray:
        X = np.asarray(X, dtype=np.float32)
        return np.stack([self._predict_row(row) for row in X])

    def _predict_row(self, row: np.ndarray) -> np.ndarray:
        # Walk every tree at once, one level per step, until all reach a leaf.
        node = self.roots.copy()
        active = np.flatnonzero(self.left[node] >= 0)
        while active.size:
            current = node[active]
            value = row[self.feature[current]]
            go_left = np.where(np.isnan(value), self.default_left[current],
                               value < self.threshold[current])
            node[active] = np.where(go_left, self.left[current], self.right[current])
            active = active[self.left[node[active]] >= 0]

        # At leaves, "threshold" holds the leaf value.
        margin = self.base_score + np.bincount(
            self.tree_class, weights=self.threshold[node], minlength=self.base_score.size)
        exp = np.exp(margin - margin.max())
        return exp / exp.sum()


def build(pickle_path: str = PICKLE_PATH, out_path: str = COMPACT_PATH) -> None:
    """Convert the pickled XGBClassifier into the compact format."""
    import json
    import pickle

    with open(pickle_path, "rb") as f:
        booster = pickle.load(f).get_booster()
    learner = json.loads(booster.save_raw("json"))["learner"]
    num_class = int(learner["learner_model_param"]["num_class"])
    model = learner["gradient_booster"]["model"]

    base = np.array(json.loads(learner["learner_model_param"]["base_score"]), dtype=np.float64)
    parts = {k: [] for k in ("feature", "threshold", "left", "right", "default_left")}
    roots, offset = [], 0
    for tree in model["trees"]:
        left = np.array(tree["left_children"], dtype=np.int32)
        right = np.array(tree["right_children"], dtype=np.int32)
        parts["left"].append(np.where(left >= 0, left + offset, -1))
        parts["right"].append(np.where(right >= 0, right + offset, -1))
        parts["feature"].append(np.array(tree["split_indices"], dtype=np.int16))
        parts["threshold"].append(np.array(tree["split_conditions"], dtype=np.float32))
        parts["default_left"].append(np.array(tree["default_left"], dtype=bool))
        roots.append(offset)
        offset += left.size

    arrays = {k: np.concatenate(v) for k, v in parts.items()}
    arrays["left"] = arrays["left"].astype(np.int32)
    arrays["right"] = arrays["right"].astype(np.int32)
    np.savez_compressed(
        out_path,
        roots=np.array(roots, dtype=np.int32),
        tree_class=np.array(model["tree_info"], dtype=np.int32),
        base_score=np.broadcast_to(base, (num_class,)).copy(),
        **arrays,
    )
    print(f"Wrote {out_path} ({os.path.getsize(out_path) / 1e6:.1f} MB, {offset} nodes)")


if __name__ == "__main__":
    build()
