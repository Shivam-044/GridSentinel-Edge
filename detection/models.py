"""Isolation Forest (normal windows) and Random Forest (labelled experiment runs)."""
from pathlib import Path

import numpy as np

from . import features

ISO, RF = "isolation_forest.joblib", "random_forest.joblib"


def _load(path):
    if not path.exists():
        return None
    import joblib  # only needed once model files exist
    return joblib.load(path)


class Models:
    def __init__(self, folder):
        folder = Path(folder)
        self.iso = _load(folder / ISO)
        self.rf = _load(folder / RF)

    @property
    def loaded(self):
        return {"isolation_forest": self.iso is not None, "random_forest": self.rf is not None}

    def score(self, f):
        out = {}
        if self.iso is None and self.rf is None:
            return out
        x = features.vector(f).reshape(1, -1)
        if self.iso is not None:
            out["iso_anomaly"] = bool(self.iso.predict(x)[0] == -1)
            out["iso_score"] = float(self.iso.score_samples(x)[0])
        if self.rf is not None:
            p = self.rf.predict_proba(x)[0]
            k = int(p.argmax())
            out["label"], out["proba"] = str(self.rf.classes_[k]), float(p[k])
        return out


def fit(X, y, folder, seed=7):
    """Fit only models supported by the supplied data and remove stale model files.

    Isolation Forest requires at least 20 normal windows. Random Forest requires
    at least two labels. A model from an older dataset is removed when the current
    data no longer meets that model's minimum requirements.
    """
    import joblib
    from sklearn.ensemble import IsolationForest, RandomForestClassifier

    X = np.asarray(X, dtype=float)
    y = np.asarray(y)
    if X.ndim != 2 or len(X) == 0 or len(X) != len(y):
        raise ValueError("X must be a non-empty 2-D matrix with one label per row")
    if not np.isfinite(X).all():
        raise ValueError("X contains NaN or infinite feature values")

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    iso_path, rf_path = folder / ISO, folder / RF
    normal = X[y == "normal"]
    iso = None
    rf = None

    if len(normal) >= 20:
        iso = IsolationForest(n_estimators=200, contamination="auto", random_state=seed).fit(normal)
        joblib.dump(iso, iso_path)
    else:
        iso_path.unlink(missing_ok=True)

    if len(np.unique(y)) >= 2:
        rf = RandomForestClassifier(
            n_estimators=300,
            class_weight="balanced",
            random_state=seed,
        ).fit(X, y)
        joblib.dump(rf, rf_path)
    else:
        rf_path.unlink(missing_ok=True)

    return {"isolation_forest": iso is not None, "random_forest": rf is not None}
