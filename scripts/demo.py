"""Start a real gateway, two independent node processes and local serving.

All data and credentials stay under the chosen directory. No external infrastructure
is created. Run with --public-data to use UCI WDBC instead of synthetic records.
"""

import argparse
import json
import secrets
import subprocess
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cohortplane.cli import initialize, write_secret
from cohortplane.sdk import Client
from examples.data import write_cohort
from scripts.prepare_wdbc import prepare


def wait_run(client, rid):
    for _ in range(180):
        result = client.run(rid)
        if result["status"] != "running":
            if result["status"] != "succeeded":
                raise RuntimeError(f"Run failed: {rid}")
            return result
        time.sleep(0.3)
    raise TimeoutError("Nodes did not finish within the demonstration deadline")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--directory", default=".state/demo")
    p.add_argument("--port", type=int, default=8787)
    p.add_argument("--inference-port", type=int, default=8790)
    p.add_argument("--public-data", action="store_true")
    args = p.parse_args()
    root = Path(args.directory).resolve()
    if root.exists():
        raise ValueError("Demo directory exists; choose another directory to preserve previous state")
    root.mkdir(parents=True, mode=0o700)
    initialize(root / "control.db", root / "owner.token")
    children = []
    log = (root / "processes.log").open("a")

    def launch(*command):
        process = subprocess.Popen(
            [sys.executable, "-m", "cohortplane.cli", *command],
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
        children.append(process)
        (root / "pids.json").write_text(json.dumps([x.pid for x in children]))

    launch("serve", "--db", str(root / "control.db"), "--port", str(args.port))
    url = f"http://127.0.0.1:{args.port}"
    try:
        for _ in range(60):
            try:
                if httpx.get(url + "/healthz").is_success:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
        else:
            raise TimeoutError("Gateway did not start")
        client = Client(url, (root / "owner.token").read_text())
        project = client.create_project(
            "Public research network" if args.public_data else "Synthetic research network"
        )
        client.project = project["id"]
        provenance = (
            prepare(root / "data") if args.public_data else {"scope": "Synthetic infrastructure fixture"}
        )
        ids = []
        for i in (1, 2):
            source = root / "data" / f"site-{i}.csv"
            if not args.public_data:
                write_cohort(source, seed=i)
            enrollment = client.enroll(f"Research node {i}")
            config = {
                **enrollment,
                "gateway": url,
                "development": True,
                "journal": str(root / f"node-{i}.db"),
                "datasets": [
                    {
                        "id": "health-cohort",
                        "path": str(source),
                        "features": ["radius", "texture"],
                        "synthetic": not args.public_data,
                        "provenance": (
                            "Public UCI WDBC records partitioned into two simulated sites. "
                            "Infrastructure demonstration, not clinical validation. DOI: 10.24432/C5DW2B."
                            if args.public_data
                            else "Deterministic synthetic infrastructure fixture; no clinical meaning."
                        ),
                    }
                ],
                "policy": {
                    "kernels": ["evaluate", "train"],
                    "allow_weight_export": True,
                    "allow_serving": True,
                    "min_subjects": 10,
                    "max_records": 10000,
                },
            }
            config_path = root / f"node-{i}.json"
            write_secret(config_path, config)
            launch("node", "--config", str(config_path))
            ids.append(enrollment["node_id"])
        for _ in range(60):
            if all(x["online"] for x in client.list("nodes")):
                break
            time.sleep(0.2)
        model = client.register_model(
            "Zero-weight baseline", {"features": ["radius", "texture"], "weights": [0, 0]}
        )
        common = {"model_id": model["id"], "node_ids": ids, "dataset_id": "health-cohort"}
        baseline = wait_run(
            client,
            client.submit(
                {"name": "Baseline / held-out cohorts", "operation": "evaluate", **common}, "demo-baseline"
            )["id"],
        )
        trained = wait_run(
            client,
            client.submit(
                {
                    "name": "Federated logistic / 6 rounds",
                    "operation": "train",
                    "rounds": 6,
                    "epochs": 15,
                    "learning_rate": 0.5,
                    **common,
                },
                "demo-training",
            )["id"],
        )
        evaluated = wait_run(
            client,
            client.submit(
                {
                    **common,
                    "model_id": trained["output_model_id"],
                    "name": "Trained model / held-out cohorts",
                    "operation": "evaluate",
                },
                "demo-trained",
            )["id"],
        )
        deployment = client.deploy("research-model", trained["output_model_id"], ids)
        write_secret(root / "inference.token", secrets.token_urlsafe(32))
        launch(
            "inference",
            "--config",
            str(root / "node-1.json"),
            "--token-file",
            str(root / "inference.token"),
            "--port",
            str(args.inference_port),
        )
        report = {
            "project": project,
            "baseline": baseline["summary"],
            "trained": evaluated["summary"],
            "training_run": trained["id"],
            "model_id": trained["output_model_id"],
            "deployment_id": deployment["id"],
            "provenance": provenance,
        }
        (root / "report.json").write_text(json.dumps(report, indent=2))
        print(
            json.dumps(
                {
                    "console": url,
                    "inference": f"http://127.0.0.1:{args.inference_port}",
                    "credential_file": str(root / "owner.token"),
                    "report": str(root / "report.json"),
                },
                indent=2,
            )
        )
    except BaseException:
        for child in children:
            child.terminate()
        raise
    finally:
        log.close()


if __name__ == "__main__":
    main()
