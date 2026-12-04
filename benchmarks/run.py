"""Controlled, single-machine experiments; never rank unlike runtime timings."""

import os

# ruff: noqa: E402
os.environ["FLWR_TELEMETRY_ENABLED"] = "0"
for name in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"]:
    os.environ[name] = "1"
import csv
import hashlib
import json
import math
import platform
import random
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import flwr
import numpy as np
from fastapi.testclient import TestClient
from flwr.server.strategy.aggregate import aggregate

from cohortplane.cli import initialize
from cohortplane.contracts import ModelSpec
from cohortplane.control.api import create_app
from cohortplane.node.kernels import execute, load_dataset, probability
from cohortplane.node.runtime import Node

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.prepare_wdbc import prepare


def stats(values):
    return {
        "median_ms": statistics.median(values),
        "min_ms": min(values),
        "max_ms": max(values),
        "samples_ms": values,
    }


def scalar(x, y, epochs, rate):
    model = {"weights": [0.0] * len(x[0]), "intercept": 0.0}
    for _ in range(epochs):
        grad = [0.0] * len(model["weights"])
        bias = 0.0
        for row, target in zip(x, y):
            error = probability(model, row) - target
            bias += error
            for i, value in enumerate(row):
                grad[i] += error * value
        r = rate / len(x)
        model["weights"] = [max(-20, min(20, w - r * g)) for w, g in zip(model["weights"], grad)]
        model["intercept"] = max(-20, min(20, model["intercept"] - r * bias))
    return np.array([*model["weights"], model["intercept"]])


def vector(x, y, epochs, rate):
    w = np.zeros(x.shape[1])
    b = 0.0
    for _ in range(epochs):
        z = x @ w + b
        p = np.exp(-np.logaddexp(0, -z))
        er = p - y
        w = np.clip(w - rate / len(x) * (x.T @ er), -20, 20)
        b = float(np.clip(b - rate / len(x) * er.sum(), -20, 20))
    return np.r_[w, b]


def kernel_bench(work):
    binary = work / "kernel-go"
    subprocess.run(["go", "build", "-o", str(binary), str(ROOT / "benchmarks/kernel.go")], check=True)
    output = []
    for n, d in [(200, 2), (1000, 16), (10000, 16)]:
        rng = random.Random(42)
        x = [[rng.uniform(-1, 1) for _ in range(d)] for _ in range(n)]
        y = [float(sum(row[:3]) > 0) for row in x]
        epochs = 10
        rate = 0.5
        xa = np.array(x)
        ya = np.array(y)
        measurements = {}
        results = {}
        # Alternate order to avoid measuring all slow runs before all fast runs.
        scalar(x, y, epochs, rate)
        vector(xa, ya, epochs, rate)
        for name in ["python", "numpy"]:
            measurements[name] = []
        for repeat in range(9):
            for name in ["python", "numpy"] if repeat % 2 == 0 else ["numpy", "python"]:
                start = time.perf_counter()
                results[name] = (
                    scalar(x, y, epochs, rate) if name == "python" else vector(xa, ya, epochs, rate)
                )
                measurements[name].append((time.perf_counter() - start) * 1000)
        payload = json.dumps({"X": x, "Y": y, "Epochs": epochs, "Rate": rate, "Repeats": 9})
        start = time.perf_counter()
        go = json.loads(subprocess.check_output([str(binary)], input=payload.encode()))
        go_process_ms = (time.perf_counter() - start) * 1000
        results["go"] = np.r_[go["weights"], go["intercept"]]
        # Verify against the real production execute path, including its schema and bounds.
        path = work / f"kernel-{n}.csv"
        features = [f"x{i}" for i in range(d)]
        write_rows(
            path, [(str(i), "train", row, int(target)) for i, (row, target) in enumerate(zip(x, y))], features
        )
        ds = {"path": str(path), "features": features}
        version = hashlib.sha256(path.read_bytes()).hexdigest()
        task = {
            "operation": "train",
            "model": {"features": features, "weights": [0] * d},
            "dataset_version": version,
            "min_subjects": 5,
            "epochs": epochs,
            "learning_rate": rate,
        }
        start = time.perf_counter()
        real = execute(task, ds, {"kernels": ["train"], "allow_weight_export": True})
        production_ms = (time.perf_counter() - start) * 1000
        ref = np.r_[real["weights"], real["intercept"]]
        errors = {name: float(np.max(np.abs(value - ref))) for name, value in results.items()}
        assert max(errors.values()) < 1e-10, errors
        output.append(
            {
                "rows": n,
                "features": d,
                "epochs": epochs,
                "python": stats(measurements["python"]),
                "numpy": stats(measurements["numpy"]),
                "go": stats(go["times_ms"]),
                "max_abs_error_vs_production": errors,
                "production_execute_one_sample_ms": production_ms,
                "go_process_including_decode_warmup_9_trials_ms": go_process_ms,
            }
        )
    return output


def write_rows(path, rows, features):
    with path.open("w") as f:
        writer = csv.writer(f)
        writer.writerow(["subject_id", "split", *features, "label"])
        writer.writerows([sid, split, *x, y] for sid, split, x, y in rows)


def metric(model, rows):
    p = [probability(model, x) for _, _, x, _ in rows]
    y = [r[3] for r in rows]
    return {
        "accuracy": sum(int(v >= 0.5) == t for v, t in zip(p, y)) / len(y),
        "log_loss": -sum(
            t * math.log(max(v, 1e-12)) + (1 - t) * math.log(max(1 - v, 1e-12)) for v, t in zip(p, y)
        )
        / len(y),
        "brier": sum((v - t) ** 2 for v, t in zip(p, y)) / len(y),
    }


def comparison(work):
    provenance = prepare(work / "wdbc")
    rows = []
    for path in sorted((work / "wdbc").glob("site-*.csv")):
        data, _ = load_dataset(path, ["radius", "texture"])
        rows.extend((sid, split, x, y) for split, items in data.items() for sid, x, y in items)
    train = [r for r in rows if r[1] == "train"]
    test = [r for r in rows if r[1] == "test"]
    cases = []
    for count in [2, 5]:
        for partition in ["iid", "label_skew"]:
            for seed in range(5):
                rng = random.Random(seed)
                shuffled = train.copy()
                rng.shuffle(shuffled)
                if partition == "label_skew":
                    shuffled.sort(key=lambda r: r[3])
                sites = (
                    [shuffled[i::count] for i in range(count)]
                    if partition == "iid"
                    else [
                        shuffled[i * len(shuffled) // count : (i + 1) * len(shuffled) // count]
                        for i in range(count)
                    ]
                )
                case = work / f"{count}-{partition}-{seed}"
                case.mkdir()
                initialize(case / "control.db", case / "owner.token")
                c = TestClient(create_app(case / "control.db"))
                h = {"Authorization": "Bearer " + (case / "owner.token").read_text()}

                def post(path, body):
                    response = c.post(path, headers=h, json=body)
                    response.raise_for_status()
                    return response.json()

                pid = post("/api/projects", {"name": "Experiment"})["id"]
                base = f"/api/projects/{pid}"
                spec = ModelSpec(features=["radius", "texture"], weights=[0, 0]).model_dump()
                mid = post(base + "/models", {"name": "baseline", "spec": spec})["id"]
                nodes = []
                datasets = []
                for i, site in enumerate(sites):
                    path = case / f"site-{i}.csv"
                    write_rows(path, site, spec["features"])
                    enrollment = post(base + "/nodes", {"name": f"node {i}"})
                    ds = {"id": "benchmark", "path": str(path), "features": spec["features"]}
                    node = Node(
                        {
                            **enrollment,
                            "gateway": "http://localhost",
                            "development": True,
                            "journal": str(case / f"node-{i}.db"),
                            "datasets": [ds],
                            "policy": {"kernels": ["train"], "allow_weight_export": True, "min_subjects": 5},
                        },
                        c,
                    )
                    node.heartbeat()
                    nodes.append(node)
                    datasets.append(ds)
                start = time.perf_counter()
                rid = post(
                    base + "/runs",
                    {
                        "name": "matched comparison",
                        "operation": "train",
                        "model_id": mid,
                        "node_ids": [n.config["node_id"] for n in nodes],
                        "dataset_id": "benchmark",
                        "rounds": 6,
                        "epochs": 15,
                        "learning_rate": 0.5,
                        "min_subjects": 5,
                    },
                )["id"]
                for _ in range(6):
                    for node in nodes:
                        assert node.once()
                run = c.get(base + "/runs/" + rid, headers=h).json()
                assert run["status"] == "succeeded"
                duration = (time.perf_counter() - start) * 1000
                models = c.get(base + "/models", headers=h).json()
                actual = next(m["spec"] for m in models if m["id"] == run["output_model_id"])
                flower_spec = spec.copy()
                start = time.perf_counter()
                for _ in range(6):
                    results = []
                    for ds in datasets:
                        task = {
                            "operation": "train",
                            "model": flower_spec,
                            "dataset_version": hashlib.sha256(Path(ds["path"]).read_bytes()).hexdigest(),
                            "min_subjects": 5,
                            "epochs": 15,
                            "learning_rate": 0.5,
                        }
                        local = execute(
                            task, ds, {"kernels": ["train"], "allow_weight_export": True, "min_subjects": 5}
                        )
                        results.append(
                            ([np.array(local["weights"]), np.array([local["intercept"]])], local["n"])
                        )
                    weights, bias = aggregate(results)
                    flower_spec = {**spec, "weights": weights.tolist(), "intercept": float(bias[0])}
                direct_ms = (time.perf_counter() - start) * 1000
                error = max(
                    abs(a - b)
                    for a, b in zip(
                        [*actual["weights"], actual["intercept"]],
                        [*flower_spec["weights"], flower_spec["intercept"]],
                    )
                )
                assert error < 1e-10
                central = scalar([r[2] for r in train], [r[3] for r in train], 90, 0.5)
                central_spec = {**spec, "weights": central[:-1].tolist(), "intercept": float(central[-1])}
                cases.append(
                    {
                        "nodes": count,
                        "partition": partition,
                        "seed": seed,
                        "site_train_counts": [len(s) for s in sites],
                        "site_positive_rates": [sum(r[3] for r in s) / len(s) for s in sites],
                        "cohortplane": metric(actual, test),
                        "flower_aggregate_same_kernel": metric(flower_spec, test),
                        "centralized_same_total_epochs": metric(central_spec, test),
                        "max_parameter_difference": error,
                        "cohortplane_inprocess_durable_run_ms": duration,
                        "flower_direct_kernel_aggregate_ms_not_runtime_comparable": direct_ms,
                        "jobs": len(run["jobs"]),
                    }
                )
                c.close()
    return {
        "source_sha256": provenance["sha256"],
        "train_records": len(train),
        "held_out_records": len(test),
        "cases": cases,
    }


def main():
    out = ROOT / "docs/research/results/architecture-benchmark.json"
    with tempfile.TemporaryDirectory(prefix="cohortplane-bench-") as tmp:
        work = Path(tmp)
        report = {
            "scope": (
                "Single-machine kernel microbenchmarks and algorithm-equivalence tests; "
                "not a distributed framework speed ranking."
            ),
            "source_sha256": {
                str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in [
                    ROOT / "benchmarks/run.py",
                    ROOT / "benchmarks/kernel.go",
                    ROOT / "src/cohortplane/node/kernels.py",
                    ROOT / "src/cohortplane/control/service.py",
                ]
            },
            "python": sys.version,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "numpy": np.__version__,
            "flower": flwr.__version__,
            "go": subprocess.check_output(["go", "version"], text=True).strip(),
            "code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            "kernel": kernel_bench(work),
            "algorithm": comparison(work),
        }
        out.write_text(json.dumps(report, indent=2) + "\n")
        print(out)
        for row in report["kernel"]:
            print(row["rows"], {name: round(row[name]["median_ms"], 3) for name in ["python", "numpy", "go"]})
        print("Matched algorithm cases:", len(report["algorithm"]["cases"]))


if __name__ == "__main__":
    main()
