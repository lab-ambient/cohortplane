"""Explicit local development bootstrap; never enabled by the control plane itself."""

import json
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cohortplane.cli import initialize, write_secret
from cohortplane.sdk import Client
from examples.data import write_cohort

root = Path("/state")
if not (root / "ready.json").exists():
    if not (root / "owner.token").exists():
        initialize(root / "control.db", root / "owner.token")
    client = Client("http://control:8787", (root / "owner.token").read_text())
    projects = client.list_projects()
    project = next((p for p in projects if p["name"] == "Local synthetic network"), None)
    project = project or client.create_project("Local synthetic network")
    client.project = project["id"]
    for i, name in enumerate(["a", "b"]):
        dest = Path("/nodes") / name
        dest.mkdir(parents=True, exist_ok=True)
        if not (dest / "config.json").exists():
            enrollment = client.enroll(f"Local node {name.upper()}")
            write_cohort(dest / "data.csv", seed=i + 1)
            write_secret(
                dest / "config.json",
                {
                    **enrollment,
                    "gateway": "http://control:8787",
                    "development": True,
                    "journal": "/node/journal.db",
                    "datasets": [
                        {
                            "id": "health-cohort",
                            "path": "/node/data.csv",
                            "features": ["radius", "texture"],
                            "synthetic": True,
                        }
                    ],
                    "policy": {
                        "kernels": ["evaluate", "train"],
                        "allow_weight_export": True,
                        "allow_serving": True,
                        "min_subjects": 10,
                    },
                },
            )
            write_secret(dest / "inference.token", secrets.token_urlsafe(32))
    client.register_model("Zero-weight baseline", {"features": ["radius", "texture"], "weights": [0, 0]})
    (root / "ready.json").write_text(json.dumps({"project": project["id"]}))
# Ensure containers can read their own state after first bootstrap or recovery.
for base in [root, Path("/nodes/a"), Path("/nodes/b")]:
    os.chown(base, 10001, 10001)
    for file in base.rglob("*"):
        os.chown(file, 10001, 10001)
print("Local network initialized. Owner credential is in the control-state volume; no secrets printed.")
