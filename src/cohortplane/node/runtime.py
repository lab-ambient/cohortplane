import json
import os
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

from cohortplane.contracts import Result, canonical, digest
from cohortplane.identity import verify
from cohortplane.node.kernels import NodeRefusal, execute, load_dataset


def safe_gateway(url, development=False):
    parsed = urlparse(url)
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Gateway URL must not contain credentials, query or fragment")
    if parsed.scheme != "https" and not (
        development and parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "control"}
    ):
        raise ValueError("HTTPS is required; explicit development mode allows loopback/Compose control")
    return url.rstrip("/")


class Node:
    def __init__(self, config, client=None):
        from cohortplane.node.onnx_runtime import TrustedOnnxRuntime

        self.config = config
        self.onnx_runtime = TrustedOnnxRuntime(config.get("model_artifacts", {}))
        self.base = safe_gateway(config["gateway"], config.get("development", False))
        self.client = client or httpx.Client(base_url=self.base, timeout=30, follow_redirects=False)
        self.headers = {"Authorization": "Bearer " + config["token"]}
        self.datasets = {d["id"]: d for d in config["datasets"]}
        journal = Path(config["journal"])
        journal.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.journal = str(journal)
        with sqlite3.connect(self.journal) as db:
            os.chmod(self.journal, 0o600)
            db.execute(
                "CREATE TABLE IF NOT EXISTS results "
                "(job TEXT PRIMARY KEY, digest TEXT NOT NULL, value TEXT NOT NULL)"
            )

    def request(self, method, path, **kwargs):
        response = self.client.request(method, path, headers=self.headers, **kwargs)
        response.raise_for_status()
        return response.json()

    def heartbeat(self):
        datasets = []
        for did, source in self.datasets.items():
            _, version = load_dataset(source["path"], source["features"])
            datasets.append(
                {
                    "id": did,
                    "measurement_id": source.get("measurement_id"),
                    "cohort_id": source.get("cohort_id"),
                    "version": version,
                    "features": source["features"],
                    "synthetic": source.get("synthetic", False),
                    "provenance": source.get(
                        "provenance", "Operator-managed dataset; provenance not supplied."
                    ),
                }
            )
        self.request(
            "POST",
            "/api/node/heartbeat",
            json={
                "datasets": datasets,
                "kernels": self.config["policy"].get("kernels", ["evaluate"]),
                "runtime": "trusted-onnx-binary-v1"
                if self.config.get("model_artifacts")
                else "trusted-logistic-v1",
            },
        )

    def confirm_freshness(self):
        checks = self.request("GET", "/api/node/freshness")
        for check in checks:
            source = self.datasets.get(check["dataset_id"])
            observed, ok = None, False
            try:
                if (
                    source
                    and source["features"] == check["features"]
                    and all(source.get(k) == check[k] for k in ("measurement_id", "cohort_id"))
                ):
                    _, observed = load_dataset(source["path"], source["features"])
                    ok = observed == check["version"]
            except (NodeRefusal, OSError):
                pass
            try:
                self.request(
                    "POST", f"/api/node/freshness/{check['id']}", json={"ok": ok, "version": observed}
                )
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code != 409:
                    raise
        return len(checks)

    def once(self):
        self.confirm_freshness()
        self.heartbeat()
        envelope = self.request("POST", "/api/node/claim")["lease"]
        if not envelope:
            return False
        task = verify(self.config["public_key"], envelope)
        if (
            task["version"] != 1
            or task["node_id"] != self.config["node_id"]
            or task["project"] != self.config["project"]
            or task["expires_at"] < time.time()
            or digest(task["model"]) != task["model_digest"]
        ):
            raise NodeRefusal("policy_denied")
        jid, lease = task["job_id"], task["lease_id"]
        try:
            if task["dataset_id"] not in self.datasets:
                raise NodeRefusal("policy_denied")
            # Re-enforce current local policy and pinned bytes on every retry.
            source = self.datasets[task["dataset_id"]]
            result = Result.model_validate(
                execute(task, source, self.config["policy"], self.onnx_runtime)
            ).model_dump()
            with sqlite3.connect(self.journal) as db:
                previous = db.execute("SELECT digest FROM results WHERE job=?", (jid,)).fetchone()
                if previous and previous[0] != digest(result):
                    raise NodeRefusal("execution_failed")
                db.execute(
                    "INSERT OR IGNORE INTO results VALUES (?,?,?)", (jid, digest(result), canonical(result))
                )
            self.request("POST", f"/api/node/jobs/{jid}/complete", json={"lease_id": lease, "result": result})
        except NodeRefusal as exc:
            self.request("POST", f"/api/node/jobs/{jid}/fail", json={"lease_id": lease, "code": exc.code})
        except (ValueError, OSError):
            self.request(
                "POST", f"/api/node/jobs/{jid}/fail", json={"lease_id": lease, "code": "execution_failed"}
            )
        return True

    def run(self, interval=2):
        while True:
            try:
                worked = self.once()
            except (httpx.HTTPError, NodeRefusal, OSError):
                # Never print source rows, exception payloads or credentials.
                print("Node connection or local policy unavailable; retrying.", flush=True)
                worked = False
            if not worked:
                time.sleep(interval)


def read_config(path):
    return json.loads(Path(path).read_text())
