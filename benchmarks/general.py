"""Domain-neutral, reproducible production-path experiments. No paid services."""

import os

# ruff: noqa: E402
for variable in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"]:
    os.environ[variable] = "1"
import argparse
import csv
import hashlib
import io
import json
import math
import platform
import random
import resource
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from fastapi.testclient import TestClient

from cohortplane.cli import initialize
from cohortplane.control.api import create_app
from cohortplane.node.kernels import execute
from cohortplane.node.runtime import Node
from cohortplane.node.serving import create_serving_app

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "wdbc": (
        17,
        "breast+cancer+wisconsin+diagnostic",
        "wdbc.data",
        "bc154869ef13f753f9e2b5a17e248cfe1ba4b6721db7c4da9f4880e40b05d3af",
    ),
    "banknote": (
        267,
        "banknote+authentication",
        "data_banknote_authentication.txt",
        "1e2acd9a2085fadf3d8145c12d3d22af853320d52294a6590c2eaf75fdc05227",
    ),
    "wine": (
        186,
        "wine+quality",
        "winequality-red.csv",
        "3ed56667f4b828242bd732d7d1dd7f2861e54432239d7fa63877014cbb0304d4",
    ),
}


def summary(samples):
    ordered = sorted(samples)
    return {
        "median_ms": statistics.median(samples),
        "p95_ms": ordered[math.ceil(len(samples) * 0.95) - 1],
        "samples_ms": samples,
    }


def dataset(name, cache):
    number, slug, member, expected = SOURCES[name]
    path = cache / (name + ".zip")
    url = f"https://archive.ics.uci.edu/static/public/{number}/{slug}.zip"
    if not path.exists():
        path.write_bytes(urlopen(url, timeout=40).read())
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected, "Public dataset archive changed"
    text = zipfile.ZipFile(io.BytesIO(raw)).read(member).decode()
    rows = list(csv.reader(io.StringIO(text), delimiter=";" if name == "wine" else ","))
    if name == "wine":
        rows = rows[1:]
    if name == "wdbc":
        values = [(list(map(float, r[2:])), int(r[1] == "M")) for r in rows]
    else:
        values = [
            (list(map(float, r[:-1])), int(float(r[-1]) >= 6) if name == "wine" else int(r[-1])) for r in rows
        ]
    return values


def write(path, rows, features):
    with path.open("w") as file:
        writer = csv.writer(file)
        writer.writerow(["record_id", "split", *features, "label"])
        writer.writerows(rows)
    return {"id": "records", "path": str(path), "features": features, "compute_backend": "numpy"}


def kernel(work):
    results = []
    for n, d in [(200, 2), (1000, 16), (10000, 16)]:
        rng = random.Random(42)
        features = [f"x{i}" for i in range(d)]
        rows = []
        for i in range(n):
            values = [rng.uniform(-1, 1) for _ in features]
            rows.append([str(i), "train", *values, int(sum(values) > 0)])
        source = write(work / "kernel.csv", rows, features)
        task = {
            "operation": "train",
            "model": {"features": features, "weights": [0.0] * d},
            "dataset_version": hashlib.sha256(Path(source["path"]).read_bytes()).hexdigest(),
            "min_subjects": 5,
            "epochs": 10,
            "learning_rate": 0.5,
        }
        policy = {"kernels": ["train"], "allow_weight_export": True}
        timings = {"scalar": [], "numpy": []}
        actual = {}
        for backend in timings:
            execute(task, {**source, "compute_backend": backend}, policy)
        for trial in range(9):
            for backend in ["scalar", "numpy"] if trial % 2 == 0 else ["numpy", "scalar"]:
                start = time.perf_counter()
                actual[backend] = execute(task, {**source, "compute_backend": backend}, policy)
                timings[backend].append((time.perf_counter() - start) * 1000)
        difference = max(
            abs(a - b)
            for a, b in zip(
                [*actual["scalar"]["weights"], actual["scalar"]["intercept"]],
                [*actual["numpy"]["weights"], actual["numpy"]["intercept"]],
            )
        )
        assert difference < 1e-10
        results.append(
            {
                "rows": n,
                "features": d,
                "epochs": 10,
                "max_parameter_difference": difference,
                **{k: summary(v) for k, v in timings.items()},
                "median_speedup": statistics.median(timings["scalar"]) / statistics.median(timings["numpy"]),
            }
        )
    return results


def domain_case(work, name, values, seed, count, partition):
    features = [f"x{i}" for i in range(len(values[0][0]))]

    # Keep identical feature vectors together even when source labels differ.
    def heldout(x):
        return int(hashlib.sha256((str(seed) + json.dumps(x)).encode()).hexdigest()[:8], 16) % 10 < 3

    train = [(i, x, y) for i, (x, y) in enumerate(values) if not heldout(x)]
    test = [(i, x, y) for i, (x, y) in enumerate(values) if heldout(x)]
    mean = np.asarray([r[1] for r in train]).mean(axis=0)
    std = np.asarray([r[1] for r in train]).std(axis=0)
    std[std == 0] = 1
    rng = random.Random(seed)
    rng.shuffle(train)
    rng.shuffle(test)
    if partition == "label_skew":
        train.sort(key=lambda row: row[2])
    parts = [[] for _ in range(count)]
    for split, rows in [("train", train), ("test", test)]:
        for i, (rid, x, y) in enumerate(rows):
            site = (
                min(count - 1, i * count // len(rows))
                if split == "train" and partition == "label_skew"
                else i % count
            )
            parts[site].append([str(rid), split, *np.clip((np.array(x) - mean) / std, -10, 10).tolist(), y])
    initialize(work / "db", work / "owner")
    with TestClient(create_app(work / "db")) as client:
        owner = {"Authorization": "Bearer " + (work / "owner").read_text()}

        def call(method, path, body=None):
            response = client.request(method, path, headers=owner, json=body)
            response.raise_for_status()
            return response.json()

        pid = call("POST", "/api/projects", {"name": name})["id"]
        prefix = "/api/projects/" + pid
        measurement = call(
            "POST",
            prefix + "/measurements",
            {
                "name": name + " training-only standardization",
                "device": "UCI numeric features",
                "firmware": "standardize-v1",
                "fields": [
                    {
                        "name": f,
                        "unit": "standardized",
                        "method": "training-only mean/std, clip [-10,10]",
                        "window_seconds": 1,
                    }
                    for f in features
                ],
            },
        )
        cohort = call(
            "POST",
            prefix + "/cohorts",
            {
                "name": name + " evaluation population",
                "definition": "Feature-group hash split",
                "inclusion": ["Public numeric records"],
                "exclusion": [],
            },
        )
        model = call(
            "POST",
            prefix + "/models",
            {"name": "zero baseline", "spec": {"features": features, "weights": [0.0] * len(features)}},
        )
        nodes = []
        sources = []
        for i, rows in enumerate(parts):
            enrollment = call("POST", prefix + "/nodes", {"name": f"simulated-site-{i}"})
            source = write(work / f"site-{i}.csv", rows, features)
            source.update(measurement_id=measurement["id"], cohort_id=cohort["id"])
            sources.append(source)
            config = {
                **enrollment,
                "gateway": "http://localhost",
                "development": True,
                "journal": str(work / f"journal-{i}"),
                "datasets": [source],
                "policy": {
                    "kernels": ["train", "evaluate"],
                    "allow_weight_export": True,
                    "allow_serving": True,
                    "min_subjects": 5,
                },
            }
            node = Node(config, client)
            node.heartbeat()
            nodes.append(node)
        ids = [node.config["node_id"] for node in nodes]

        def finish(rid):
            for _ in range(30):
                run = call("GET", prefix + "/runs/" + rid)
                if run["status"] != "running":
                    assert run["status"] == "succeeded", run["status"]
                    return run
                for node in nodes:
                    node.once()
            raise AssertionError("run did not complete")

        start = time.perf_counter()
        trained = finish(
            call(
                "POST",
                prefix + "/runs",
                {
                    "name": "domain training",
                    "operation": "train",
                    "model_id": model["id"],
                    "node_ids": ids,
                    "dataset_id": "records",
                    "rounds": 6,
                    "epochs": 10,
                    "learning_rate": 0.3,
                    "min_subjects": 5,
                },
            )["id"]
        )
        scope = call(
            "POST",
            prefix + "/scopes",
            {
                "name": "mechanism validation",
                "capability": "binary-classification",
                "model_id": trained["output_model_id"],
                "measurement_id": measurement["id"],
                "cohort_id": cohort["id"],
                "dataset_id": "records",
                "node_ids": ids,
                "rules": [{"metric": "accuracy", "operator": "gte", "threshold": 0}],
                "min_records_per_node": 5,
            },
        )
        plan = call(
            "POST",
            prefix + "/validation-plans",
            {"name": "domain validation", "scope_ids": [scope["id"]], "budget": count},
        )
        launched = call("POST", prefix + "/validation-plans/" + plan["id"] + "/execute")
        evaluated = finish(launched["run_ids"][0])
        call("PUT", prefix + "/governance-policy", {"require_evidence": True})
        deployment = call(
            "POST",
            prefix + "/deployments",
            {
                "name": "governed",
                "model_id": trained["output_model_id"],
                "node_ids": ids,
                "scope_id": scope["id"],
            },
        )
        with TestClient(create_serving_app(nodes[0], "x" * 32)) as local:
            body = {
                "features": dict(zip(features, [0.0] * len(features))),
                "measurement_id": measurement["id"],
                "cohort_id": cohort["id"],
            }
            before = local.post(
                "/predict/" + deployment["id"], headers={"Authorization": "Bearer " + "x" * 32}, json=body
            ).status_code
            call("POST", prefix + "/evidence-resources/cohort/" + cohort["id"] + "/revoke")
            after = local.post(
                "/predict/" + deployment["id"], headers={"Authorization": "Bearer " + "x" * 32}, json=body
            ).status_code
        assert [before, after] == [200, 503]
        positive = sum(r[2] for r in train) >= len(train) / 2
        baseline = sum(r[2] == positive for r in test) / len(test)
        return {
            "dataset": name,
            "seed": seed,
            "nodes": count,
            "partition": partition,
            "train_records": len(train),
            "test_records": len(test),
            "features": len(features),
            "majority_baseline_accuracy": baseline,
            "metrics": evaluated["summary"],
            "jobs": len(trained["jobs"]) + len(evaluated["jobs"]),
            "training_to_revocation_ms": (time.perf_counter() - start) * 1000,
            "inference_statuses": [before, after],
            "gate_threshold": 0,
            "gate_meaning": "Mechanism check, not a quality qualification",
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="docs/research/results/general-runtime.json")
    parser.add_argument("--cache", default=".state/general-data")
    args = parser.parse_args()
    cache = Path(args.cache)
    cache.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="cohortplane-general-") as directory:
        work = Path(directory)
        results = {"kernel": kernel(work), "domains": [], "scale": []}
        for name in SOURCES:
            data = dataset(name, cache)
            for seed in [11, 29, 47]:
                for count in [2, 5]:
                    for partition in ["iid", "label_skew"]:
                        path = work / f"{name}-{seed}-{count}-{partition}"
                        path.mkdir()
                        results["domains"].append(domain_case(path, name, data, seed, count, partition))
            print(name, "12 cases completed", flush=True)
        data = dataset("banknote", cache)
        for count in [8, 16, 32]:
            for trial in range(3):
                path = work / f"scale-{count}-{trial}"
                path.mkdir()
                results["scale"].append(domain_case(path, "banknote", data, 11, count, "iid"))
            print(count, "node scale passed", flush=True)
    results.update(
        scope="Single-machine production paths; simulated sites, not real-world predictive validation",
        platform=platform.platform(),
        hardware=f"{platform.machine()} · {os.cpu_count()} logical CPUs",
        python=sys.version,
        numpy=np.__version__,
        code_base=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        sources=SOURCES,
        wall_seconds=time.perf_counter() - started,
        main_peak_rss_platform_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    paths = [Path(__file__), *ROOT.joinpath("src/cohortplane").rglob("*.py")]
    results["source_sha256"] = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths
    }
    Path(args.output).write_text(json.dumps(results, indent=2) + "\n")
    print(args.output, results["wall_seconds"], flush=True)


if __name__ == "__main__":
    main()
