"""Evaluate on held-out experiment runs: python -m detection.evaluate.

The split is stratified by label and grouped by experiment ID. Windows from one
experiment can never appear in both train and test.
"""
import json
import sqlite3
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import StratifiedGroupKFold

from gateway import settings
from . import dataset, rules


def grouped_split(y, groups, seed=7):
    """Create a reproducible two-fold split with no experiment-level leakage."""
    y = np.asarray(y)
    groups = np.asarray(groups)
    if y.ndim != 1 or groups.ndim != 1 or len(y) != len(groups) or len(y) == 0:
        raise ValueError("labels and experiment groups must be non-empty 1-D arrays of equal length")

    labels = np.unique(y)
    group_count = len(np.unique(groups))
    if group_count < 4:
        raise ValueError("Need at least four independent finished experiment runs before evaluation.")

    group_counts = {
        str(label): len(np.unique(groups[y == label]))
        for label in labels
    }
    insufficient = {label: count for label, count in group_counts.items() if count < 2}
    if insufficient:
        detail = ", ".join(f"{label}: {count}" for label, count in insufficient.items())
        raise ValueError(
            "Need at least two independent experiment runs for every observed label "
            f"to evaluate both folds. Current run counts: {detail}."
        )

    splitter = StratifiedGroupKFold(n_splits=2, shuffle=True, random_state=seed)
    train, test = next(splitter.split(np.zeros(len(y)), y, groups))
    expected = set(labels)
    if set(y[train]) != expected or set(y[test]) != expected:
        raise ValueError(
            "A stratified group split could not place every label in both train and test. "
            "Record more independent runs for the missing labels and retry."
        )
    if set(groups[train]) & set(groups[test]):
        raise RuntimeError("Experiment leakage detected: a run appears in both evaluation folds.")

    return train, test


def latency(db_path):
    """Seconds from the start of each non-normal run to its first recorded alert."""
    con = sqlite3.connect(str(db_path))
    try:
        exps = pd.read_sql_query(
            "select id, scenario, started from experiments "
            "where ended is not null and scenario != 'normal'",
            con,
        )
        ev = pd.read_sql_query(
            "select experiment_id, ts, label from events where label != 'normal'",
            con,
        )
    finally:
        con.close()

    out = {}
    for e in exps.itertuples():
        hits = ev[(ev.experiment_id == e.id) & (ev.ts >= e.started)]
        if len(hits):
            out.setdefault(e.scenario, []).append(float(hits.ts.min() - e.started))
    return {k: {"mean_s": float(np.mean(v)), "runs": len(v)} for k, v in out.items()}


def main():
    cfg = settings.load()
    db = settings.resolve(cfg["gateway"]["db_path"])
    baseline = rules.load_baseline(settings.resolve(cfg["gateway"]["baseline_path"]))
    X, y, groups = dataset.build(db, cfg, baseline)

    if len(X) == 0:
        raise SystemExit("No finished hardware experiment windows are available for evaluation.")

    try:
        train, test = grouped_split(y, groups)
    except ValueError as err:
        raise SystemExit(str(err)) from err

    rf = RandomForestClassifier(
        n_estimators=300,
        class_weight="balanced",
        random_state=7,
    ).fit(X[train], y[train])
    pred = rf.predict(X[test])
    labels = sorted(set(y))
    p, r, f1, _ = precision_recall_fscore_support(
        y[test],
        pred,
        labels=labels,
        average="macro",
        zero_division=0,
    )
    normal = y[test] == "normal"
    report = {
        "runs": {
            "train": int(len(set(groups[train]))),
            "test": int(len(set(groups[test]))),
            "split": "StratifiedGroupKFold (2 folds; grouped by experiment ID)",
        },
        "windows": {"train": int(len(train)), "test": int(len(test))},
        "accuracy": float(accuracy_score(y[test], pred)),
        "precision_macro": float(p),
        "recall_macro": float(r),
        "f1_macro": float(f1),
        "false_positive_rate": float((pred[normal] != "normal").mean()) if normal.any() else None,
        "labels": labels,
        "confusion_matrix": confusion_matrix(y[test], pred, labels=labels).tolist(),
        "detection_latency": latency(db),
    }
    folder = settings.ROOT / "data" / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"eval_{time.strftime('%Y%m%d_%H%M%S')}.json"
    path.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print("saved to", path)


if __name__ == "__main__":
    main()
