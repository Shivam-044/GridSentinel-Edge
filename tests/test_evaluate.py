import numpy as np
import pytest

from detection.evaluate import grouped_split


def test_grouped_split_keeps_runs_separate_and_preserves_each_class():
    # Four independent runs per class, with several windows per run.
    y = np.array(["normal"] * 8 + ["cyber_anomaly"] * 8)
    groups = np.array([1] * 2 + [2] * 2 + [3] * 2 + [4] * 2
                      + [5] * 2 + [6] * 2 + [7] * 2 + [8] * 2)

    train, test = grouped_split(y, groups)

    assert set(groups[train]).isdisjoint(set(groups[test]))
    assert set(y[train]) == {"normal", "cyber_anomaly"}
    assert set(y[test]) == {"normal", "cyber_anomaly"}


def test_grouped_split_rejects_too_few_independent_runs():
    y = np.array(["normal"] * 4 + ["cyber_anomaly"] * 4)
    groups = np.array([1] * 4 + [2] * 4)

    with pytest.raises(ValueError, match="at least four"):
        grouped_split(y, groups)


def test_grouped_split_rejects_labels_from_only_one_run():
    # Four runs exist overall, but only one independent normal run.
    y = np.array(["normal"] * 4 + ["cyber_anomaly"] * 12)
    groups = np.array([1] * 4 + [2] * 4 + [3] * 4 + [4] * 4)

    with pytest.raises(ValueError, match="two independent experiment runs"):
        grouped_split(y, groups)
