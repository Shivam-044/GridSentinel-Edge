"""Build labelled feature windows with the same sensor mode used by live detection."""
import sqlite3

import numpy as np
import pandas as pd

from . import decision, features

STEP_S = 2.0


def _rows(df):
    return [{
        "ts": r["arrival_ts"],
        "seq_flag": r["seq_flag"] if isinstance(r["seq_flag"], str) else None,
        "same": bool(r["same"]),
        "bus_v": r["bus_v"], "current_a": r["current_a"], "power_w": r["power_w"],
        "vsense_v": None if pd.isna(r["vsense_v"]) else r["vsense_v"],
        "relay_on": None if pd.isna(r["relay_on"]) else bool(r["relay_on"]),
    } for r in df.to_dict("records")]


def build(db_path, cfg, baseline=None):
    """Return feature vectors, scenario labels, and experiment IDs for each window.

    The complete baseline is accepted because single-meter mode needs both the
    lamp-1 base current and the learned lamp-2 current. Passing only the base
    current would silently produce runtime/training feature mismatch.
    """
    if baseline is None:
        baseline = {}
    elif isinstance(baseline, (int, float)):
        # Keep compatibility with callers that previously supplied base_current_a.
        baseline = {"base_current_a": float(baseline)}
    elif not isinstance(baseline, dict):
        raise TypeError("baseline must be a dictionary, a number, or None")

    base_current = baseline.get("base_current_a")
    lamp2_current = baseline.get("lamp2_current_a")
    single_meter = not cfg.get("sensing", {}).get("branch_meter", True)
    window_s = cfg["gateway"]["window_s"]

    X, y, groups = [], [], []
    con = sqlite3.connect(str(db_path))
    try:
        exps = pd.read_sql_query(
            "select * from experiments where ended is not null order by id", con
        )
        for e in exps.itertuples():
            tel = pd.read_sql_query(
                "select * from telemetry where experiment_id = ? order by arrival_ts",
                con,
                params=(int(e.id),),
            )
            if tel.empty or (tel.fw == "simulator").any():
                continue  # synthetic simulator records never enter physical-testbed training

            a, b = (_rows(tel[tel.node_id == n]) for n in ("A", "B"))
            label = decision.SCENARIO_LABEL[e.scenario]
            t = tel.arrival_ts.min() + window_s
            while t <= e.ended:
                ra = [r for r in a if t - window_s < r["ts"] <= t]
                rb = [r for r in b if t - window_s < r["ts"] <= t]
                sample = features.window(
                    ra,
                    rb,
                    base_current,
                    lamp2_current,
                    single_meter=single_meter,
                )
                X.append(features.vector(sample))
                y.append(label)
                groups.append(int(e.id))
                t += STEP_S
    finally:
        con.close()

    return np.asarray(X, dtype=float), np.asarray(y), np.asarray(groups, dtype=int)
