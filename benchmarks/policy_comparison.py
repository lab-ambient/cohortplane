"""Matched decision checks: Cohortplane vs an explicit policy and MLflow + that policy adapter."""

import os

os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
# ruff: noqa: E402
import csv
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

import mlflow
from mlflow.models import EvaluationResult, MetricThreshold
from mlflow.models.evaluation.validation import ModelValidationFailedException

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_evidence import decision, evaluate, governed
from test_platform import system

from cohortplane.control.service import object_row, update


def reference_metrics(workspace, nodes, sid, now):
    """Our independently authored adapter; never reads Cohortplane decision or passed fields."""
    scope = next(x for x in workspace["scope"] if x["id"] == sid)
    measurement = next(x for x in workspace["measurement"] if x["id"] == scope["measurement_id"])
    cohort = next(x for x in workspace["cohort"] if x["id"] == scope["cohort_id"])
    entries = [x for x in workspace["evidence"] if x["scope_id"] == sid]
    latest = max(entries, key=lambda x: (x["evaluated_at"], x["created"])) if entries else None
    flags = {
        "measurement_current": not measurement.get("superseded_by") and not measurement.get("revoked"),
        "cohort_current": not cohort.get("superseded_by") and not cohort.get("revoked"),
        "scope_current": not scope.get("revoked"),
        "has_evidence": latest is not None,
    }
    for nid in scope["node_ids"]:
        node = next(n for n in nodes if n["id"] == nid)
        source = next((x for x in node["datasets"] if x["id"] == scope["dataset_id"]), None)
        flags[nid + ":available"] = node["enabled"] and now - node["seen"] <= 120
        flags[nid + ":context"] = (
            source is not None
            and source.get("measurement_id") == scope["measurement_id"]
            and source.get("cohort_id") == scope["cohort_id"]
        )
        flags[nid + ":version"] = (
            latest is not None and source is not None and latest["datasets"].get(nid) == source["version"]
        )
    metrics = {k: float(bool(v)) for k, v in flags.items()}
    thresholds = {k: (1.0, True) for k in metrics}
    if latest:
        for key, value in {
            "evidence_current": not latest.get("revoked"),
            "unexpired": latest["expires_at"] > now,
        }.items():
            metrics[key] = float(value)
            thresholds[key] = (1.0, True)
        for i, check in enumerate(latest["checks"]):
            key = f"check_{i}"
            metrics[key] = check["value"]
            thresholds[key] = (
                (scope["min_records_per_node"], True)
                if check["metric"] == "records"
                else (check["threshold"], check["operator"] == "gte")
            )
    return metrics, thresholds


def mlflow_decision(metrics, thresholds):
    try:
        mlflow.validate_evaluation_results(
            validation_thresholds={
                k: MetricThreshold(threshold=t, greater_is_better=direction)
                for k, (t, direction) in thresholds.items()
            },
            candidate_result=EvaluationResult(metrics=metrics, artifacts={}),
        )
        return True
    except ModelValidationFailedException:
        return False


def case(root, event):
    fixture = system.__wrapped__(root)
    g = governed.__wrapped__(fixture)
    c, h, prefix, model, nodes, app, _ = fixture
    _, post, measurement, cohort, scope, body = g
    pid = prefix.rsplit("/", 1)[1]
    if event == "one_site_fails_pooled_passes":
        for i, node in enumerate(nodes):
            path = Path(node.config["datasets"][0]["path"])
            rows = list(csv.reader(path.read_text().splitlines()))
            for row in rows[1:]:
                row[-1] = str(i)
            with path.open("w") as stream:
                csv.writer(stream).writerows(rows)
            node.heartbeat()
        scope = post(
            "/scopes",
            {
                **body,
                "name": "Per-site threshold",
                "rules": [{"metric": "accuracy", "operator": "gte", "threshold": 0.5}],
            },
        )
        g = fixture, post, measurement, cohort, scope, body
    evaluate(g)
    eid = decision(g)["evidence_id"]

    def patch(kind, oid, transform):
        with app.state.store.tx() as db:
            value = object_row(db, pid, kind, oid)
            transform(value)
            update(db, oid, value)

    if event in {"measurement_revoked", "cohort_revoked", "scope_revoked", "evidence_revoked"}:
        kind = event.split("_")[0]
        oid = {
            "measurement": measurement["id"],
            "cohort": cohort["id"],
            "scope": scope["id"],
            "evidence": eid,
        }[kind]
        post(f"/evidence-resources/{kind}/{oid}/revoke", {})
    elif event == "measurement_superseded":
        post(
            "/measurements",
            {k: measurement[k] for k in ["name", "device", "firmware", "fields"]}
            | {"supersedes": measurement["id"]},
        )
    elif event == "expired":
        patch("evidence", eid, lambda x: x.update(expires_at=time.time() - 5))
    elif event == "node_offline":
        patch("node", nodes[0].config["node_id"], lambda x: x.update(seen=0))
    elif event == "node_disabled":
        c.put(prefix + "/nodes/" + nodes[0].config["node_id"] + "/disable", headers=h).raise_for_status()
    elif event == "dataset_changed":
        path = Path(nodes[0].config["datasets"][0]["path"])
        with path.open("a") as file:
            file.write("new-record,test,.2,1\n")
        nodes[0].heartbeat()
    elif event == "context_changed":
        nodes[0].config["datasets"][0]["measurement_id"] = "another-definition"
        nodes[0].heartbeat()
    elif event == "refreshed_after_expiry":
        patch("evidence", eid, lambda x: x.update(expires_at=time.time() - 5))
        evaluate(g)
    actual = decision(g)
    workspace = c.get(prefix + "/evidence-workspace", headers=h).json()
    live_nodes = c.get(prefix + "/nodes", headers=h).json()
    metrics, thresholds = reference_metrics(workspace, live_nodes, scope["id"], time.time())
    reference = all(metrics[k] >= t if higher else metrics[k] <= t for k, (t, higher) in thresholds.items())
    external = mlflow_decision(metrics, thresholds)
    ours = actual["status"] == "eligible"
    expected = event in {"valid", "refreshed_after_expiry"}
    assert ours == reference == external == expected, event
    c.close()
    return {
        "event": event,
        "expected_allow": expected,
        "cohortplane_allow": ours,
        "explicit_reference_allow": reference,
        "mlflow_with_adapter_allow": external,
        "cohortplane_reasons": actual["reasons"],
        "input_condition_count": len(metrics),
    }


def main():
    events = [
        "valid",
        "measurement_superseded",
        "measurement_revoked",
        "cohort_revoked",
        "scope_revoked",
        "evidence_revoked",
        "expired",
        "node_offline",
        "node_disabled",
        "dataset_changed",
        "context_changed",
        "one_site_fails_pooled_passes",
        "refreshed_after_expiry",
    ]
    rows = []
    with tempfile.TemporaryDirectory(prefix="cohortplane-policy-") as temporary:
        for trial in range(3):
            for event in events:
                path = Path(temporary) / f"{event}-{trial}"
                path.mkdir()
                rows.append({"trial": trial, **case(path, event)})
    report = {
        "experiment_author": "Lab Ambient",
        "input_owner": "Lab Ambient synthetic fixtures, not real user data",
        "mlflow_version": mlflow.__version__,
        "scope": (
            "Decision-rule comparison only. Metadata adapter authored by Lab Ambient. "
            "MLflow validates provided metrics, not native metadata discovery or serving enforcement. "
            "No runtime latency or implementation-effort ranking."
        ),
        "cases": rows,
        "source_sha256": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [
                Path(__file__),
                ROOT / "tests/test_platform.py",
                ROOT / "tests/test_evidence.py",
                ROOT / "src/cohortplane/control/evidence.py",
            ]
        },
    }
    path = ROOT / "docs/research/results/policy-comparison.json"
    path.write_text(json.dumps(report, indent=2) + "\n")
    print("Policy comparison:", len(rows), "cases, all three implementations agree")


if __name__ == "__main__":
    main()
