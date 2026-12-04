"""Reproduce applicability invalidation and recovery on a disposable public-data network."""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import httpx

from cohortplane.sdk import Client

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", default=".state/evidence-demo")
    parser.add_argument("--port", type=int, default=8800)
    parser.add_argument("--inference-port", type=int, default=8801)
    args = parser.parse_args()
    root = Path(args.directory).resolve()
    if (root / "evidence-report.json").exists():
        raise ValueError("Evidence demo already exists; choose a fresh directory")
    if not (root / "report.json").exists():
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/demo.py"),
                "--public-data",
                "--directory",
                str(root),
                "--port",
                str(args.port),
                "--inference-port",
                str(args.inference_port),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    report = json.loads((root / "report.json").read_text())
    url = f"http://127.0.0.1:{args.port}"
    client = Client(url, (root / "owner.token").read_text(), report["project"]["id"])

    def restart(measurement, cohort):
        for path in root.glob("node-*.json"):
            cfg = json.loads(path.read_text())
            cfg["datasets"][0].update(measurement_id=measurement["id"], cohort_id=cohort["id"])
            path.write_text(json.dumps(cfg, indent=2))
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/local_processes.py"),
                "restart",
                "--directory",
                str(root),
                "--port",
                str(args.port),
                "--inference-port",
                str(args.inference_port),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        for _ in range(100):
            try:
                nodes = client.list("nodes")
                if nodes and all(
                    n.get("datasets") and n["datasets"][0].get("measurement_id") == measurement["id"]
                    for n in nodes
                ):
                    return nodes
            except httpx.HTTPError:
                pass
            time.sleep(0.1)
        raise TimeoutError("Node bindings did not update")

    def validate(scopes, name):
        plan = client.plan_validation(name, [s["id"] for s in scopes], len(scopes) * 2)
        submitted = client.execute_plan(plan["id"])
        for _ in range(200):
            runs = [client.run(r) for r in submitted["run_ids"]]
            if all(r["status"] == "succeeded" for r in runs):
                return submitted
            if any(r["status"] in ["failed", "cancelled"] for r in runs):
                raise RuntimeError("Validation run failed")
            time.sleep(0.1)
        raise TimeoutError("Evaluation did not finish")

    try:
        cohort = client.register_cohort(
            {
                "name": "WDBC held-out research cohort",
                "definition": (
                    "The fixed held-out split in the public WDBC reproduction. "
                    "Two simulated sites, not independent hospitals."
                ),
                "inclusion": ["Public WDBC records assigned to the test split"],
                "exclusion": ["Training split records"],
            }
        )
        measurement_body = {
            "name": "WDBC fixed-transform features v1",
            "device": "UCI WDBC public measurements",
            "firmware": "fixed-transform-v1",
            "fields": [
                {"name": "radius", "unit": "normalized", "method": "(radius - 15) / 10", "window_seconds": 1},
                {
                    "name": "texture",
                    "unit": "normalized",
                    "method": "(texture - 20) / 10",
                    "window_seconds": 1,
                },
            ],
        }
        m1 = client.register_measurement(measurement_body)
        nodes = restart(m1, cohort)
        scope_body = {
            "name": "WDBC research applicability v1",
            "capability": "research-classification",
            "model_id": report["model_id"],
            "measurement_id": m1["id"],
            "cohort_id": cohort["id"],
            "dataset_id": "health-cohort",
            "node_ids": [n["id"] for n in nodes],
            "rules": [{"metric": "accuracy", "operator": "gte", "threshold": 0.75}],
            "min_records_per_node": 30,
            "valid_for_seconds": 604800,
        }
        old = client.register_scope(scope_body)
        validate([old], "Initial applicability validation")
        before = client.capability_decision(old["id"])
        assert before["status"] == "eligible"
        deployment = client.deploy("governed-v1", report["model_id"], scope_body["node_ids"], old["id"])
        client.set_governance(True)
        headers = {"Authorization": "Bearer " + (root / "inference.token").read_text()}
        payload = {
            "features": {"radius": 0.2, "texture": 0.1},
            "measurement_id": m1["id"],
            "cohort_id": cohort["id"],
        }
        inference = f"http://127.0.0.1:{args.inference_port}"
        allowed = httpx.post(inference + "/predict/" + deployment["id"], headers=headers, json=payload)
        assert allowed.status_code == 200, allowed.text
        m2 = client.register_measurement(
            {
                **measurement_body,
                "name": "WDBC fixed-transform features v2",
                "firmware": "fixed-transform-v2-reviewed",
                "supersedes": m1["id"],
            }
        )
        blocked = client.capability_decision(old["id"])
        assert blocked["status"] == "blocked"
        denied = httpx.post(inference + "/predict/" + deployment["id"], headers=headers, json=payload)
        assert denied.status_code == 503
        restart(m2, cohort)
        current = client.register_scope(
            {**scope_body, "name": "WDBC current research scope", "measurement_id": m2["id"]}
        )
        strict = client.register_scope(
            {
                **scope_body,
                "name": "Strict accuracy requirement",
                "measurement_id": m2["id"],
                "rules": [{"metric": "accuracy", "operator": "gte", "threshold": 0.99}],
                "priority": 90,
            }
        )
        validate([current, strict], "Validate new version and strict criteria")
        assert client.capability_decision(current["id"])["status"] == "eligible"
        assert client.capability_decision(strict["id"])["status"] == "blocked"
        new_deployment = client.deploy(
            "governed-v2", report["model_id"], scope_body["node_ids"], current["id"]
        )
        payload["measurement_id"] = m2["id"]
        restored = httpx.post(inference + "/predict/" + new_deployment["id"], headers=headers, json=payload)
        assert restored.status_code == 200, restored.text
        draft = client.plan_validation(
            "Revalidate unresolved scope", [old["id"], current["id"], strict["id"]], 2
        )
        result = {
            "scope": (
                "Public data on simulated sites. Version-only change invalidates evidence; "
                "not device validation or clinical proof."
            ),
            "before": before,
            "after_revision": blocked,
            "inference_statuses": [allowed.status_code, denied.status_code, restored.status_code],
            "current_scope_id": current["id"],
            "strict_scope_id": strict["id"],
            "deployment_id": new_deployment["id"],
            "draft_plan_id": draft["id"],
            "project_id": client.project,
        }
        (root / "evidence-report.json").write_text(json.dumps(result, indent=2))
        print(
            json.dumps(
                {
                    "console": url + "/#evidence",
                    "credential_file": str(root / "owner.token"),
                    "report": str(root / "evidence-report.json"),
                    "inference_statuses": result["inference_statuses"],
                },
                indent=2,
            )
        )
    finally:
        client.close()


if __name__ == "__main__":
    main()
