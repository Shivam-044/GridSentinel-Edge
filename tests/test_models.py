import numpy as np
import pytest

from detection import models


def test_single_class_training_removes_stale_random_forest(tmp_path):
    folder = tmp_path / "models"
    folder.mkdir()
    (folder / models.RF).write_bytes(b"stale model")
    X = np.ones((20, 3), dtype=float)
    y = np.array(["normal"] * 20)

    result = models.fit(X, y, folder)
    loaded = models.Models(folder)

    assert result == {"isolation_forest": True, "random_forest": False}
    assert loaded.loaded == {"isolation_forest": True, "random_forest": False}
    assert not (folder / models.RF).exists()


def test_two_class_training_removes_stale_isolation_forest_when_normal_count_is_low(tmp_path):
    folder = tmp_path / "models"
    folder.mkdir()
    (folder / models.ISO).write_bytes(b"stale model")
    X = np.arange(18, dtype=float).reshape(6, 3)
    y = np.array(["normal"] * 3 + ["cyber_anomaly"] * 3)

    result = models.fit(X, y, folder)
    loaded = models.Models(folder)

    assert result == {"isolation_forest": False, "random_forest": True}
    assert loaded.loaded == {"isolation_forest": False, "random_forest": True}
    assert not (folder / models.ISO).exists()


def test_training_rejects_non_finite_features(tmp_path):
    X = np.array([[1.0, float("nan")]])
    y = np.array(["normal"])

    with pytest.raises(ValueError, match="NaN or infinite"):
        models.fit(X, y, tmp_path)
