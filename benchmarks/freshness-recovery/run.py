"""Real process interruption and explicit recovery, with identical manual control."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from cohortplane.evidence_contracts import ScopeInput
from cohortplane.sdk import Client, FreshnessError, InferenceClient

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
root = ROOT / ".state/freshness-recovery-v1"
port, inference_port = 8820, 8821
if not (root / "evidence-report.json").exists():
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/evidence_demo.py"),
            "--directory",
            str(root),
            "--port",
            str(port),
            "--inference-port",
            str(inference_port),
        ],
        check=True,
    )
else:
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/local_processes.py"),
            "start",
            "--directory",
            str(root),
            "--port",
            str(port),
            "--inference-port",
            str(inference_port),
        ],
        check=True,
    )
    time.sleep(1)
report = json.loads((root / "report.json").read_text())
evidence = json.loads((root / "evidence-report.json").read_text())
admin = Client(f"http://127.0.0.1:{port}", (root / "owner.token").read_text(), report["project"]["id"])
client = InferenceClient(f"http://127.0.0.1:{inference_port}", (root / "inference.token").read_text())
result = {"transport": "actual loopback HTTP, separate OS processes", "scenarios": [], "failures": []}
try:
    for _ in range(200):
        nodes = admin.list("nodes")
        if nodes and all(time.time() - n.get("seen", 0) < 5 for n in nodes):
            break
        time.sleep(0.1)
    else:
        raise TimeoutError("Restarted nodes did not heartbeat")
    scopes = admin.evidence_workspace()["scope"]
    old = next(s for s in scopes if s["id"] == evidence["current_scope_id"])
    body = {k: v for k, v in old.items() if k in ScopeInput.model_fields}
    body.update(name="Recovery confirmation", freshness_max_age_seconds=5)
    scope = admin.register_scope(body)
    plan = admin.plan_validation("Evaluate recovery scope", [scope["id"]], 2)
    runs = admin.execute_plan(plan["id"])
    for _ in range(200):
        if all(admin.run(r)["status"] == "succeeded" for r in runs["run_ids"]):
            break
        time.sleep(0.1)
    assert admin.capability_decision(scope["id"])["status"] == "eligible"
    d = admin.deploy("recovery", report["model_id"], scope["node_ids"], scope["id"])["id"]
    payload = {
        "features": {"radius": 0.2, "texture": 0.1},
        "measurement_id": scope["measurement_id"],
        "cohort_id": scope["cohort_id"],
    }

    def manual(timeout=10):
        check = client.request("POST", f"/freshness/{d}")
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            state = client.request("GET", f"/freshness/{d}/{check['id']}")
            if state["status"] == "ready":
                return client.request("POST", f"/predict/{d}", json={**payload, "freshness_id": check["id"]})
            if state["status"] != "pending":
                raise FreshnessError(state)
            time.sleep(0.1)
        raise FreshnessError({**state, "status": "client_timeout"})

    a = client.predict_fresh(d, **payload, timeout=10)
    b = manual()
    result["scenarios"].append(
        {
            "case": "unchanged",
            "sdk": "allowed",
            "manual": "allowed",
            "outputs_equal": a["prediction"] == b["prediction"],
        }
    )
    processes = json.loads((root / "pids.json").read_text())
    remote = next(
        pid
        for pid in processes
        if "node-2.json" in subprocess.check_output(["ps", "-p", str(pid), "-o", "args="], text=True)
    )
    os.kill(remote, signal.SIGTERM)
    time.sleep(0.3)
    assert admin.capability_decision(scope["id"])["status"] == "eligible"
    remote_id = json.loads((root / "node-2.json").read_text())["node_id"]
    started = time.perf_counter()
    try:
        client.predict_fresh(d, **payload, timeout=3)
        raise AssertionError("missing node accepted")
    except FreshnessError as error:
        waiting = [n["node_id"] for n in error.state.get("nodes", []) if n["state"] == "waiting"]
        assert remote_id in waiting, error.state
        result["scenarios"].append(
            {
                "case": "remote_process_stopped",
                "status": error.state["status"],
                "missing_nodes_identified": len(waiting),
                "expected_remote_identified": True,
                "seconds": time.perf_counter() - started,
            }
        )
    try:
        manual(timeout=3)
        raise AssertionError("manual control accepted missing node")
    except FreshnessError as error:
        assert remote_id in [n["node_id"] for n in error.state.get("nodes", []) if n["state"] == "waiting"]
        result["scenarios"][-1]["manual"] = "client_timeout; same remote identified"
    log = (root / "processes.log").open("a")
    process = subprocess.Popen(
        [sys.executable, "-m", "cohortplane.cli", "node", "--config", str(root / "node-2.json")],
        stdout=log,
        stderr=log,
        start_new_session=True,
    )
    processes.append(process.pid)
    (root / "pids.json").write_text(json.dumps(processes))
    log.close()
    a = client.predict_fresh(d, **payload, timeout=10)
    b = manual()
    result["scenarios"].append(
        {
            "case": "remote_process_restarted",
            "sdk": "allowed",
            "manual": "allowed",
            "outputs_equal": a["prediction"] == b["prediction"],
        }
    )
except Exception as error:
    result["failures"].append({"type": type(error).__name__, "message": str(error)})
    raise
finally:
    (HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    client.close()
    admin.close()
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/local_processes.py"), "stop", "--directory", str(root)],
        check=True,
    )
