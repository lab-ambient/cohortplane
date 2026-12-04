"""Loopback HTTP + abrupt controller-restart experiment using disposable state."""

# ruff: noqa: E402
import json
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

from cohortplane.cli import initialize
from cohortplane.node.runtime import Node
from cohortplane.sdk import Client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.data import write_cohort


def experiment(root, trial):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    initialize(root / "control.db", root / "owner.token")
    process = None
    nodes = []
    client = None
    log = (root / "server.log").open("w")

    def start():
        p = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "cohortplane.cli",
                "serve",
                "--db",
                str(root / "control.db"),
                "--port",
                str(port),
            ],
            stdout=log,
            stderr=log,
        )
        for _ in range(200):
            if p.poll() is not None:
                raise RuntimeError("Controller failed to start")
            try:
                if httpx.get(url + "/healthz", timeout=0.2).is_success:
                    return p
            except httpx.HTTPError:
                pass
            time.sleep(0.02)
        p.terminate()
        p.wait()
        raise TimeoutError("Controller start timeout")

    try:
        process = start()
        client = Client(url, (root / "owner.token").read_text())
        client.project = client.create_project("Recovery experiment")["id"]
        for i in range(2):
            path = root / f"data-{i}.csv"
            write_cohort(path, seed=i)
            config = {
                **client.enroll(f"node {i}"),
                "gateway": url,
                "development": True,
                "journal": str(root / f"node-{i}.db"),
                "datasets": [
                    {
                        "id": "benchmark",
                        "path": str(path),
                        "features": ["radius", "texture"],
                        "synthetic": True,
                    }
                ],
                "policy": {"kernels": ["train"], "allow_weight_export": True, "min_subjects": 5},
            }
            node = Node(config)
            node.heartbeat()
            nodes.append(node)
        mid = client.register_model("baseline", {"features": ["radius", "texture"], "weights": [0, 0]})["id"]
        body = {
            "name": "recovery",
            "operation": "train",
            "model_id": mid,
            "node_ids": [n.config["node_id"] for n in nodes],
            "dataset_id": "benchmark",
            "rounds": 6,
            "epochs": 15,
            "learning_rate": 0.5,
        }
        results = {}
        for mode in ["uninterrupted", "controller_sigkill_after_round_1"]:
            start_time = time.perf_counter()
            rid = client.submit(body, mode)["id"]
            for node in nodes:
                assert node.once()
            before = client.run(rid)
            assert before["round"] == 2
            completed_before = {j["id"] for j in before["jobs"] if j["status"] == "succeeded"}
            restart_ms = None
            if mode != "uninterrupted":
                restart_start = time.perf_counter()
                process.kill()
                process.wait()
                process = start()
                restart_ms = (time.perf_counter() - restart_start) * 1000
            for _ in range(5):
                for node in nodes:
                    assert node.once()
            after = client.run(rid)
            assert after["status"] == "succeeded"
            completed_after = {j["id"] for j in after["jobs"] if j["status"] == "succeeded"}
            assert completed_before <= completed_after and len(completed_after) == 12
            spec = next(m["spec"] for m in client.list("models") if m["id"] == after["output_model_id"])
            results[mode] = {
                "wall_ms": (time.perf_counter() - start_time) * 1000,
                "restart_to_health_ms": restart_ms,
                "completed_jobs": len(completed_after),
                "preserved_completed_jobs": len(completed_before),
                "weights": spec["weights"],
                "intercept": spec["intercept"],
            }
        a, b = results.values()
        assert a["weights"] == b["weights"] and a["intercept"] == b["intercept"]
        return {"trial": trial, "results": results, "recovered_model_exactly_matches": True}
    finally:
        for node in nodes:
            node.client.close()
        if client:
            client.close()
        if process and process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
        log.close()


def main():
    reports = []
    with tempfile.TemporaryDirectory(prefix="cohortplane-recovery-") as temporary:
        for i in range(5):
            root = Path(temporary) / str(i)
            root.mkdir()
            reports.append(experiment(root, i))
    path = ROOT / "docs/research/results/controller-recovery.json"
    path.write_text(
        json.dumps(
            {
                "scope": (
                    "Five sequential loopback trials. Real separate gateway process and HTTP; "
                    "node execution driven synchronously, without the production idle polling sleep. "
                    "Abrupt failure between rounds, not in-flight transaction or disk failure. "
                    "No competitor recovery test."
                ),
                "trials": reports,
            },
            indent=2,
        )
        + "\n"
    )
    print(path)


if __name__ == "__main__":
    main()
