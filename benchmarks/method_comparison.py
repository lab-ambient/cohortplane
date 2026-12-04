"""Matched quality comparison using actual Flower strategies, not runtime timing rankings."""

import os

# ruff: noqa: E402
os.environ["FLWR_TELEMETRY_ENABLED"] = "0"
for variable in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"]:
    os.environ[variable] = "1"
import csv
import hashlib
import json
import platform
import sqlite3
import tempfile
from pathlib import Path

import flwr
import numpy as np
from flwr.common import Code, FitRes, Status, ndarrays_to_parameters, parameters_to_ndarrays
from flwr.server.strategy import FedAdam, FedAvg
from general import ROOT, SOURCES, dataset, domain_case, write

from cohortplane.node.kernels import execute

POLICY = {"kernels": ["train", "evaluate"], "allow_weight_export": True, "min_subjects": 5}


def call(model, source, operation):
    return execute(
        {
            "operation": operation,
            "model": model,
            "dataset_version": hashlib.sha256(Path(source["path"]).read_bytes()).hexdigest(),
            "min_subjects": 5,
            "epochs": 10,
            "learning_rate": 0.3,
        },
        source,
        POLICY,
    )


def evaluate(model, sources):
    values = [call(model, source, "evaluate") for source in sources]
    total = sum(row["n"] for row in values)
    return {
        "n": total,
        "accuracy": sum(r["tp"] + r["tn"] for r in values) / total,
        "brier": sum(r["brier_sum"] for r in values) / total,
        "log_loss": sum(r["loss_sum"] for r in values) / total,
    }


def compare(work, name, values, seed, count, partition):
    ours = domain_case(work, name, values, seed, count, partition)
    with sqlite3.connect(work / "db") as db:
        trained = json.loads(
            db.execute(
                "SELECT body FROM objects WHERE kind='model' ORDER BY created DESC LIMIT 1"
            ).fetchone()[0]
        )["spec"]
    features = trained["features"]
    sources = [
        {"path": str(work / f"site-{i}.csv"), "features": features, "compute_backend": "numpy"}
        for i in range(count)
    ]
    baseline = {**trained, "weights": [0.0] * len(features), "intercept": 0.0}
    results = {"cohortplane_fedavg": evaluate(trained, sources)}
    parameter_difference = None
    for name, factory in [("flower_fedavg", FedAvg), ("flower_fedadam", FedAdam)]:
        initial = ndarrays_to_parameters([np.zeros(len(features)), np.array([0.0])])
        strategy = factory(
            initial_parameters=initial,
            min_fit_clients=count,
            min_available_clients=count,
            fit_metrics_aggregation_fn=lambda _: {},
            **(
                {"eta": 0.1, "eta_l": 0.3, "beta_1": 0.9, "beta_2": 0.99, "tau": 1e-9}
                if name == "flower_fedadam"
                else {}
            ),
        )
        model = dict(baseline)
        for round_id in range(1, 7):
            fits = []
            for source in sources:
                local = call(model, source, "train")
                parameters = ndarrays_to_parameters(
                    [np.array(local["weights"]), np.array([local["intercept"]])]
                )
                # ClientProxy is unused by these aggregation implementations; no fake runtime is timed.
                fits.append((None, FitRes(Status(Code.OK, ""), parameters, local["n"], {})))
            aggregated, _ = strategy.aggregate_fit(round_id, fits, [])
            weights, bias = parameters_to_ndarrays(aggregated)
            model = {**baseline, "weights": weights.tolist(), "intercept": float(bias[0])}
        results[name] = evaluate(model, sources)
        if name == "flower_fedavg":
            parameter_difference = max(
                abs(a - b)
                for a, b in zip(
                    [*trained["weights"], trained["intercept"]], [*model["weights"], model["intercept"]]
                )
            )
            assert parameter_difference < 1e-10
    pooled_rows = []
    for source in sources:
        with open(source["path"]) as file:
            reader = csv.reader(file)
            next(reader)
            pooled_rows.extend(reader)
    pooled = write(work / "central.csv", pooled_rows, features)
    model = dict(baseline)
    for _ in range(6):
        local = call(model, pooled, "train")
        model = {**baseline, "weights": local["weights"], "intercept": local["intercept"]}
    results["centralized_gradient_descent"] = evaluate(model, sources)
    for metric in ["accuracy", "brier", "log_loss"]:
        assert abs(ours["metrics"][metric] - results["cohortplane_fedavg"][metric]) < 1e-12
    return {
        "dataset": ours["dataset"],
        "seed": seed,
        "nodes": count,
        "partition": partition,
        "train_records": ours["train_records"],
        "test_records": ours["test_records"],
        "features": len(features),
        "methods": results,
        "fedavg_max_parameter_difference": parameter_difference,
        "site_file_sha256": [hashlib.sha256(Path(s["path"]).read_bytes()).hexdigest() for s in sources],
    }


def main():
    cases = []
    cache = ROOT / ".state/general-data"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cohortplane-methods-") as directory:
        for name in SOURCES:
            values = dataset(name, cache)
            for seed in [11, 29, 47]:
                for count in [2, 5]:
                    for partition in ["iid", "label_skew"]:
                        work = Path(directory) / f"{name}-{seed}-{count}-{partition}"
                        work.mkdir()
                        cases.append(compare(work, name, values, seed, count, partition))
            print(name, "12 paired method comparisons complete", flush=True)
    report = {
        "scope": (
            "Quality only: actual Flower strategies, not deployment runtime. "
            "Fixed configurations; no tuning or runtime speed ranking."
        ),
        "data_owner": "UCI dataset creators; CC BY 4.0, attribution in fair-comparison.md",
        "experiment_author": "Lab Ambient",
        "flower_version": flwr.__version__,
        "numpy_version": np.__version__,
        "platform": platform.platform(),
        "training": {
            "rounds": 6,
            "local_epochs": 10,
            "local_rate": 0.3,
            "initialization": "zeros",
            "threshold": 0.5,
            "centralized_epochs": 60,
            "fed_adam_server": {"eta": 0.1, "beta_1": 0.9, "beta_2": 0.99, "tau": 1e-9},
        },
        "sources": SOURCES,
        "cases": cases,
        "source_sha256": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [
                Path(__file__),
                ROOT / "benchmarks/general.py",
                ROOT / "src/cohortplane/node/kernels.py",
                ROOT / "src/cohortplane/node/vector.py",
                ROOT / "src/cohortplane/control/service.py",
            ]
        },
    }
    path = ROOT / "docs/research/results/method-comparison.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print(path)


if __name__ == "__main__":
    main()
