"""Dataset generation must match the live detector's configured sensor mode."""
import copy

import pytest

from detection import dataset, features
from gateway import settings
from gateway.db import Store

BASELINE = {"base_current_a": 0.4, "lamp2_current_a": 0.4, "nodes": {}}


def _record_run(db_path):
    store = Store(db_path)
    experiment_id = store.start_experiment("single-meter fixture", "normal", "A", "current_a", {}, now=1000.0)

    for index in range(21):
        ts = 1000.0 + index * 0.5
        common = {
            "seq": index + 1,
            "uptime_ms": (index + 1) * 500,
            "ts": ts,
            "seq_flag": None,
            "same": False,
            "injected": False,
            "raw": None,
            "scenario": "normal",
            "experiment_id": experiment_id,
        }
        store.add_telemetry({
            **common,
            "node_id": "A",
            "bus_v": 12.0,
            "current_a": 0.8,
            "power_w": 9.6,
            "vsense_v": 12.0,
            "relay_on": None,
            "rssi": -55,
            "fw": "node-a-test",
        })
        store.add_telemetry({
            **common,
            "node_id": "B",
            "bus_v": 0.0,
            "current_a": 0.0,
            "power_w": 0.0,
            "vsense_v": None,
            "relay_on": True,
            "rssi": -55,
            "fw": "node-b-test",
        })

    store.end_experiment(experiment_id, now=1010.0)
    store.conn.close()


def test_single_meter_dataset_uses_relay_aware_residual_and_no_cross_meter_voltage(tmp_path):
    db_path = tmp_path / "single-meter.db"
    _record_run(db_path)
    cfg = copy.deepcopy(settings.load())
    cfg["sensing"]["branch_meter"] = False

    X, labels, groups = dataset.build(db_path, cfg, BASELINE)

    assert X.shape == (1, len(features.FEATURE_NAMES))
    assert labels.tolist() == ["normal"]
    assert len(set(groups)) == 1
    assert X[0, features.FEATURE_NAMES.index("resid")] == 0.0
    assert X[0, features.FEATURE_NAMES.index("vab")] == 0.0


def test_dual_meter_dataset_uses_cross_meter_residual(tmp_path):
    db_path = tmp_path / "dual-meter.db"
    _record_run(db_path)
    cfg = copy.deepcopy(settings.load())
    cfg["sensing"]["branch_meter"] = True

    X, _, _ = dataset.build(db_path, cfg, BASELINE)

    assert X[0, features.FEATURE_NAMES.index("resid")] == pytest.approx(0.4)
    assert X[0, features.FEATURE_NAMES.index("vab")] == pytest.approx(12.0)
