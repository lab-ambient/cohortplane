"""Real trained forests through production control/node/evidence routes."""

import csv
import hashlib
import json
import platform
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
import skl2onnx
import sklearn
from fastapi.testclient import TestClient
from skl2onnx import to_onnx
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, brier_score_loss, log_loss
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import MinMaxScaler

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from general import SOURCES, dataset  # noqa: E402

from cohortplane.cli import initialize
from cohortplane.contracts import parse_model
from cohortplane.control.api import create_app
from cohortplane.node.kernels import NodeRefusal
from cohortplane.node.onnx_runtime import TrustedOnnxRuntime
from cohortplane.node.runtime import Node
from cohortplane.node.serving import create_serving_app

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metrics(y, p):
    return dict(accuracy=accuracy_score(y, p >= 0.5), brier=brier_score_loss(y, p), log_loss=log_loss(y, p))


def run(name, seed, cache, *, check_local_freshness=False, freshness_probe=None):
    values = dataset(name, cache)
    x = np.asarray([v[0] for v in values], dtype=np.float32)
    y = np.asarray([v[1] for v in values])
    train, test = train_test_split(np.arange(len(y)), test_size=0.3, stratify=y, random_state=seed)
    scaler = MinMaxScaler(feature_range=(-1, 1)).fit(x[train])
    a = np.clip(scaler.transform(x[train]), -10, 10).astype(np.float32)
    b = np.clip(scaler.transform(x[test]), -10, 10).astype(np.float32)
    forest = RandomForestClassifier(n_estimators=64, max_depth=6, random_state=seed, n_jobs=1).fit(
        a, y[train]
    )
    graph = to_onnx(forest, a[:1], options={id(forest): {"zipmap": False}}, target_opset=18)
    # Converter uses symbolic batch by default: explicitly fix this exported
    # artifact to the node's documented single-record contract.
    graph.graph.input[0].type.tensor_type.shape.dim[0].dim_value = 1
    for output in graph.graph.output:
        output.type.tensor_type.shape.dim[0].dim_value = 1
    raw = graph.SerializeToString()
    checksum = hashlib.sha256(raw).hexdigest()
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    session = ort.InferenceSession(raw, sess_options=options, providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name
    output_name = next(o.name for o in session.get_outputs() if o.type == "tensor(float)")
    start = time.perf_counter()
    direct = np.array([session.run([output_name], {input_name: v.reshape(1, -1)})[0][0, 1] for v in b])
    direct_seconds = time.perf_counter() - start
    reference = forest.predict_proba(b)[:, 1]
    features = [f"x{i}" for i in range(x.shape[1])]
    spec = dict(
        kind="onnx-binary-v1",
        features=features,
        artifact_sha256=checksum,
        input_name=input_name,
        output_name=output_name,
    )
    spec = parse_model(spec).model_dump()
    record = dict(
        dataset=name,
        seed=seed,
        train_records=len(train),
        test_records=len(test),
        artifact_sha256=checksum,
        artifact_bytes=len(raw),
        split_sha256=hashlib.sha256(train.tobytes() + test.tobytes()).hexdigest(),
        sklearn=metrics(y[test], reference),
        direct_ort=metrics(y[test], direct),
        sklearn_ort_max_probability_difference=float(abs(reference - direct).max()),
        direct_ort_seconds=direct_seconds,
    )
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        model_path = work / "forest.onnx"
        model_path.write_bytes(raw)
        initialize(work / "db", work / "token")
        app = create_app(work / "db")
        client = TestClient(app)
        owner = {"Authorization": "Bearer " + (work / "token").read_text()}

        def call(method, path, body=None):
            response = client.request(method, path, headers=owner, json=body)
            assert response.is_success, (path, response.status_code, response.text)
            return response.json()

        pid = call("POST", "/api/projects", {"name": name})["id"]
        prefix = "/api/projects/" + pid
        m = call("POST", prefix + "/models", {"name": "Frozen forest", "spec": spec})
        measure = call(
            "POST",
            prefix + "/measurements",
            dict(
                name="Train-only MinMax",
                device="UCI numeric features",
                firmware="1",
                fields=[
                    dict(
                        name=f,
                        unit="normalized",
                        method="Train-only MinMax [-1,1], clip [-10,10]",
                        window_seconds=1,
                    )
                    for f in features
                ],
            ),
        )
        cohort = call(
            "POST",
            prefix + "/cohorts",
            dict(
                name="Heldout UCI records",
                definition="Stratified 30 percent record holdout",
                inclusion=["Public records"],
            ),
        )
        nodes = []
        for i, part in enumerate(np.array_split(np.arange(len(test)), 3)):
            path = work / f"site-{i}.csv"
            with path.open("w") as stream:
                writer = csv.writer(stream)
                writer.writerow(["record_id", "split", *features, "label"])
                for j in part:
                    writer.writerow([f"row-{test[j]}", "test", *b[j].tolist(), int(y[test[j]])])
            enrollment = call("POST", prefix + "/nodes", {"name": f"Local partition {i}"})
            source = dict(
                id="records",
                path=str(path),
                features=features,
                measurement_id=measure["id"],
                cohort_id=cohort["id"],
                synthetic=False,
                provenance=f"UCI {name}, seed{seed}, stratified record holdout, partition{i}",
            )
            config = {
                **enrollment,
                "gateway": "http://localhost",
                "development": True,
                "journal": str(work / f"journal-{i}"),
                "datasets": [source],
                "model_artifacts": {checksum: str(model_path)},
                "policy": dict(kernels=["evaluate"], allow_serving=True, min_subjects=5),
            }
            node = Node(config, client)
            node.heartbeat()
            nodes.append(node)
        scope = call(
            "POST",
            prefix + "/scopes",
            dict(
                name="Research parity gate",
                capability="binary-research",
                model_id=m["id"],
                measurement_id=measure["id"],
                cohort_id=cohort["id"],
                dataset_id="records",
                node_ids=[n.config["node_id"] for n in nodes],
                rules=[dict(metric="accuracy", operator="gte", threshold=0.5)],
                min_records_per_node=5,
            ),
        )
        deployment_body = dict(
            name="forest",
            model_id=m["id"],
            node_ids=[n.config["node_id"] for n in nodes],
            scope_id=scope["id"],
        )
        missing = client.post(prefix + "/deployments", headers=owner, json=deployment_body).status_code
        start = time.perf_counter()
        run = call(
            "POST",
            prefix + "/runs",
            dict(
                name="ONNX evaluation",
                operation="evaluate",
                model_id=m["id"],
                node_ids=deployment_body["node_ids"],
                dataset_id="records",
                scope_id=scope["id"],
                min_subjects=5,
            ),
        )
        for _ in range(10):
            for n in nodes:
                n.once()
            run = call("GET", prefix + "/runs/" + run["id"])
            if run["status"] != "running":
                break
        record["production_evaluation_seconds"] = time.perf_counter() - start
        assert run["status"] == "succeeded", run
        record["cohortplane_summary"] = run["summary"]
        record["nodes"] = [
            dict(
                n=j["result"]["n"],
                tp=j["result"]["tp"],
                tn=j["result"]["tn"],
                fp=j["result"]["fp"],
                fn=j["result"]["fn"],
            )
            for j in run["jobs"]
        ]
        local = np.array([nodes[0].onnx_runtime.prepare(spec)(v.tolist()) for v in b])
        record["cohortplane"] = metrics(y[test], local)
        record["ort_cohortplane_max_probability_difference"] = float(abs(direct - local).max())
        assert np.array_equal(direct, local)
        assert abs(record["cohortplane_summary"]["accuracy"] - record["direct_ort"]["accuracy"]) < 1e-12
        decision = call("GET", prefix + "/scopes/" + scope["id"] + "/decision")
        record["gate"] = {"missing_evidence_http": missing, "after_evaluation": decision["status"]}
        if decision["status"] == "eligible":
            deployed = call("POST", prefix + "/deployments", deployment_body)
            infer = TestClient(create_serving_app(nodes[0], "x" * 40))
            headers = {"Authorization": "Bearer " + "x" * 40}
            payload = dict(
                features=dict(zip(features, b[0].tolist(), strict=True)),
                measurement_id=measure["id"],
                cohort_id=cohort["id"],
            )
            route = "/predict/" + deployed["id"]
            record["gate"]["eligible_prediction_http"] = infer.post(
                route, headers=headers, json=payload
            ).status_code
            if check_local_freshness:
                source = Path(next(iter(nodes[0].datasets.values()))["path"])
                original = source.read_bytes()
                timings = []
                for _ in range(21):
                    started = time.perf_counter()
                    response = infer.post(route, headers=headers, json=payload)
                    timings.append(time.perf_counter() - started)
                    assert response.status_code == 200
                record["local_freshness"] = {"dataset_bytes": len(original), "request_seconds": timings}
                source.write_bytes(original + b"\n")
                record["local_freshness"]["controller_before_heartbeat"] = call(
                    "GET", prefix + "/scopes/" + scope["id"] + "/decision"
                )["status"]
                record["local_freshness"]["unreported_local_change_http"] = infer.post(
                    route, headers=headers, json=payload
                ).status_code
                source.write_bytes(original)
                record["local_freshness"]["restored_http"] = infer.post(
                    route, headers=headers, json=payload
                ).status_code
                remote = Path(next(iter(nodes[1].datasets.values()))["path"])
                old_remote = remote.read_bytes()
                remote.write_bytes(old_remote + b"\n")
                record["local_freshness"]["unreported_other_node_change_http"] = infer.post(
                    route, headers=headers, json=payload
                ).status_code
                remote.write_bytes(old_remote)
            if freshness_probe is not None:
                record["cross_node_freshness"] = freshness_probe(locals())
            model_path.write_bytes(b"changed")
            record["gate"]["changed_artifact_http"] = infer.post(
                route, headers=headers, json=payload
            ).status_code
            model_path.write_bytes(raw)
            call("POST", prefix + "/evidence-resources/evidence/" + decision["evidence_id"] + "/revoke", {})
            record["gate"]["revoked_prediction_http"] = infer.post(
                route, headers=headers, json=payload
            ).status_code
        try:
            TrustedOnnxRuntime({}).prepare(spec)
        except NodeRefusal:
            record["unconfigured_artifact_refused"] = True
        else:
            record["unconfigured_artifact_refused"] = False
    return record


def main():
    cache = ROOT / ".state/onnx-public-data"
    cache.mkdir(exist_ok=True)
    result = {
        "protocol_sha256": sha(HERE / "protocol.json"),
        "platform": platform.platform(),
        "versions": {
            "sklearn": sklearn.__version__,
            "skl2onnx": skl2onnx.__version__,
            "onnxruntime": ort.__version__,
            "numpy": np.__version__,
        },
        "source_archives": {k: v for k, v in SOURCES.items() if k in ["wdbc", "banknote"]},
        "runs": [],
    }
    assert not (HERE / "results.json").exists()
    for name in ["wdbc", "banknote"]:
        for seed in [7, 19, 43]:
            entry = run(name, seed, cache)
            result["runs"].append(entry)
            (cache / "partial-results.json").write_text(json.dumps(result, indent=2) + "\n")
            print(name, seed, entry["cohortplane"], entry["gate"], flush=True)
    (HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
