"""Train optional models from finished hardware experiments: python -m detection.train."""
from collections import Counter

from gateway import settings
from . import dataset, models, rules


def main():
    cfg = settings.load()
    baseline = rules.load_baseline(settings.resolve(cfg["gateway"]["baseline_path"]))
    X, y, _ = dataset.build(settings.resolve(cfg["gateway"]["db_path"]), cfg, baseline)
    if len(X) == 0:
        raise SystemExit("No finished hardware experiments yet. Record runs from the dashboard first.")

    counts = Counter(map(str, y))
    print("windows per label:", dict(counts))
    if "normal" not in counts:
        raise SystemExit("At least one finished 'normal' run is required to train the baseline model.")

    if len(counts) < 2:
        print("Only the normal class is available. Isolation Forest may be trained; Random Forest is skipped.")

    result = models.fit(X, y, settings.resolve(cfg["gateway"]["models_dir"]))
    print("models saved:")
    print("  Isolation Forest:", "trained" if result["isolation_forest"] else "skipped (need at least 20 normal windows)")
    print("  Random Forest:", "trained" if result["random_forest"] else "skipped (need at least 2 distinct labels)")
    print("Restart the gateway to load the updated model files.")


if __name__ == "__main__":
    main()
