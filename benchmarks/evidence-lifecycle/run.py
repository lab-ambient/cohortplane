"""Exercise real node evaluation and governed inference under controlled invalidations."""

import argparse
import csv
import hashlib
import json
import platform
import random
import subprocess
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from cohortplane.cli import initialize
from cohortplane.control.api import create_app
from cohortplane.node.runtime import Node
from cohortplane.node.serving import create_serving_app

HERE = Path(__file__).resolve().parent


def run_case(seed, case):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        initialize(root / "control.db", root / "owner.token")
        app = create_app(root / "control.db")
        client = TestClient(app)
        auth = {"Authorization": "Bearer " + (root / "owner.token").read_text()}
        pid = client.post("/api/projects", headers=auth, json={"name": "Lifecycle study"}).json()["id"]
        route = "/api/projects/" + pid

        def post(path, body):
            response = client.post(route + path, headers=auth, json=body)
            if response.status_code >= 300:
                raise RuntimeError(response.text)
            return response.json()

        model = post("/models", {"name": "Frozen logistic", "spec": {"features": ["x"], "weights": [2.0]}})
        measurement_body = {
            "name": "Signal",
            "device": "synthetic",
            "firmware": "1",
            "fields": [
                {"name": "x", "unit": "normalized", "method": "synthetic fixture", "window_seconds": 1}
            ],
        }
        measurement = post("/measurements", measurement_body)
        cohort = post(
            "/cohorts",
            {"name": "Synthetic cohort", "definition": "Generated records", "inclusion": ["Generated rows"]},
        )
        nodes = []
        for i in range(2):
            enrollment = post("/nodes", {"name": f"node-{i}"})
            path = root / f"data-{i}.csv"
            rng = random.Random(seed + i)
            with path.open("w") as f:
                writer = csv.writer(f)
                writer.writerow(["record_id", "split", "x", "label"])
                for j in range(80):
                    x = rng.uniform(-1, 1)
                    writer.writerow([f"{i}-{j}", "test" if j < 40 else "train", x, int(x > 0)])
            config = {
                **enrollment,
                "gateway": "http://localhost",
                "development": True,
                "journal": str(root / f"n-{i}.db"),
                "datasets": [
                    {
                        "id": "audit-data",
                        "features": ["x"],
                        "path": str(path),
                        "synthetic": True,
                        "measurement_id": measurement["id"],
                        "cohort_id": cohort["id"],
                    }
                ],
                "policy": {
                    "kernels": ["evaluate", "train"],
                    "allow_weight_export": True,
                    "allow_serving": True,
                    "min_subjects": 10,
                },
            }
            n = Node(config, client)
            n.heartbeat()
            nodes.append(n)
        scope = post(
            "/scopes",
            {
                "name": "Current evidence",
                "capability": "audit-score",
                "model_id": model["id"],
                "measurement_id": measurement["id"],
                "cohort_id": cohort["id"],
                "dataset_id": "audit-data",
                "node_ids": [n.config["node_id"] for n in nodes],
                "rules": [{"metric": "accuracy", "operator": "gte", "threshold": 0.9}],
                "min_records_per_node": 10,
            },
        )

        def evaluate():
            plan = post("/validation-plans", {"name": "Re-evaluate", "scope_ids": [scope["id"]], "budget": 2})
            run_id = post("/validation-plans/" + plan["id"] + "/execute", {})["run_ids"][0]
            for _ in range(30):
                run = client.get(route + "/runs/" + run_id, headers=auth).json()
                if run["status"] != "running":
                    if run["status"] != "succeeded":
                        raise RuntimeError(str(run))
                    return run["summary"]
                for n in nodes:
                    n.once()
            raise RuntimeError("evaluation timeout")

        before_eval = evaluate()
        deployment = post(
            "/deployments",
            {
                "name": "governed",
                "model_id": model["id"],
                "node_ids": [n.config["node_id"] for n in nodes],
                "scope_id": scope["id"],
            },
        )
        infer = TestClient(create_serving_app(nodes[0], "a" * 40))

        def predict():
            return infer.post(
                "/predict/" + deployment["id"],
                headers={"Authorization": "Bearer " + "a" * 40},
                json={"features": {"x": 0.2}, "measurement_id": measurement["id"], "cohort_id": cohort["id"]},
            )

        def decision():
            return client.get(route + "/scopes/" + scope["id"] + "/decision", headers=auth).json()

        initial = decision()
        before = predict()
        if case == "evidence_revoked":
            post("/evidence-resources/evidence/" + initial["evidence_id"] + "/revoke", {})
        if case == "measurement_superseded":
            post("/measurements", {**measurement_body, "firmware": "2", "supersedes": measurement["id"]})
        if case == "cohort_revoked":
            post("/evidence-resources/cohort/" + cohort["id"] + "/revoke", {})
        if case.startswith("data_changed"):
            with Path(nodes[1].config["datasets"][0]["path"]).open("a") as f:
                f.write("new-record,test,0.7,1\n")
            if case.endswith("_reported"):
                nodes[1].heartbeat()
        after_decision = decision()
        after = predict()
        row = {
            "seed": seed,
            "case": case,
            "before_evaluation": before_eval,
            "initial_decision": initial["status"],
            "before_http": before.status_code,
            "after_decision": after_decision["status"],
            "reasons": after_decision["reasons"],
            "after_http": after.status_code,
            "after_response": after.json(),
            "static_approval_would_allow": before.status_code == 200,
            "expected_block": case not in ("control_unchanged", "data_changed_unreported"),
        }
        if case in ("evidence_revoked", "data_changed_reported"):
            row["revalidation"] = evaluate()
            row["recovery_http"] = predict().status_code
        if case == "data_changed_unreported":
            nodes[1].heartbeat()
            row["after_reporting_http"] = predict().status_code
            row["after_reporting_reasons"] = decision()["reasons"]
        row["matches_declared_expectation"] = (after.status_code == 503) == row["expected_block"]
        return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / "protocol.json").read_text())
    report = {
        "protocol_sha256": hashlib.sha256((HERE / "protocol.json").read_bytes()).hexdigest(),
        "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "platform": platform.platform(),
        "scope": protocol["limitations"],
        "rows": [],
    }
    for seed in protocol["seeds"]:
        for case in protocol["cases"]:
            try:
                row = run_case(seed, case)
            except Exception as error:
                row = {"seed": seed, "case": case, "execution_error": repr(error)}
            report["rows"].append(row)
            (args.out / "results.json").write_text(json.dumps(report, indent=2) + "\n")
            print(seed, case, row.get("after_http"), row.get("execution_error", ""), flush=True)


if __name__ == "__main__":
    main()
