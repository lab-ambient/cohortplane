import time

import pytest
from fastapi.testclient import TestClient
from test_platform import finish, system  # noqa: F401

from cohortplane.control.service import object_row, update
from cohortplane.node.serving import create_serving_app


@pytest.fixture
def governed(system):  # noqa: F811
    c, h, r, m, nodes, app, path = system

    def post(route, body):
        response = c.post(r + route, headers=h, json=body)
        assert response.status_code < 300, response.text
        return response.json()

    measurement = post(
        "/measurements",
        {
            "name": "Signal v1",
            "device": "research",
            "firmware": "1",
            "fields": [
                {"name": "x", "unit": "normalized", "method": "fixed transform", "window_seconds": 60}
            ],
        },
    )
    cohort = post(
        "/cohorts",
        {
            "name": "Research cohort",
            "definition": "Synthetic positive and negative fixtures",
            "inclusion": ["Fixture records"],
        },
    )
    for node in nodes:
        node.config["datasets"][0].update(measurement_id=measurement["id"], cohort_id=cohort["id"])
        node.heartbeat()
    scope_body = {
        "name": "Research scoring",
        "capability": "research-score",
        "model_id": m["id"],
        "measurement_id": measurement["id"],
        "cohort_id": cohort["id"],
        "dataset_id": "test-data",
        "node_ids": [n.config["node_id"] for n in nodes],
        "rules": [{"metric": "accuracy", "operator": "gte", "threshold": 0.3}],
        "min_records_per_node": 10,
    }
    scope = post("/scopes", scope_body)
    return system, post, measurement, cohort, scope, scope_body


def evaluate(g):
    s, post, _, _, scope, _ = g
    plan = post("/validation-plans", {"name": "Validate", "scope_ids": [scope["id"]], "budget": 2})
    assert plan["estimated_cost"] == 2 and len(plan["selected"]) == 1
    launched = post("/validation-plans/" + plan["id"] + "/execute", {})
    duplicate = post("/validation-plans/" + plan["id"] + "/execute", {})
    assert launched["run_ids"] == duplicate["run_ids"]
    run = finish(s, launched["run_ids"][0])
    assert run["status"] == "succeeded"
    return plan, run


def decision(g):
    s, _, _, _, scope, _ = g
    c, h, r, *_ = s
    return c.get(r + "/scopes/" + scope["id"] + "/decision", headers=h).json()


def test_governed_lifecycle_runtime_and_revision(governed):
    s, post, measurement, cohort, scope, _ = governed
    c, h, r, m, nodes, app, path = s
    assert decision(governed)["reasons"] == ["evidence_missing"]
    deploy = {
        "name": "guarded",
        "model_id": m["id"],
        "node_ids": [n.config["node_id"] for n in nodes],
        "scope_id": scope["id"],
    }
    assert c.post(r + "/deployments", headers=h, json=deploy).status_code == 409
    evaluate(governed)
    assert decision(governed)["status"] == "eligible"
    d = post("/deployments", deploy)
    infer = TestClient(create_serving_app(nodes[0], "a" * 40))
    headers = {"Authorization": "Bearer " + "a" * 40}
    payload = {"features": {"x": 0.2}, "measurement_id": measurement["id"], "cohort_id": cohort["id"]}
    assert infer.post("/predict/" + d["id"], headers=headers, json=payload).status_code == 200
    assert (
        infer.post("/predict/" + d["id"], headers=headers, json={"features": {"x": 0.2}}).status_code == 409
    )
    next_body = {k: measurement[k] for k in ["name", "device", "firmware", "fields"]}
    next_body.update(firmware="2", supersedes=measurement["id"])
    post("/measurements", next_body)
    assert "measurement_superseded" in decision(governed)["reasons"]
    assert infer.post("/predict/" + d["id"], headers=headers, json=payload).status_code == 503
    assert c.post(r + "/measurements", headers=h, json=next_body).status_code == 409


def test_expiry_data_change_and_revocation(governed):
    s, post, _, _, scope, _ = governed
    c, h, r, m, nodes, app, path = s
    evaluate(governed)
    eid = decision(governed)["evidence_id"]
    with app.state.store.tx() as db:
        row = db.execute("SELECT project FROM objects WHERE id=?", (eid,)).fetchone()
        e = object_row(db, row["project"], "evidence", eid)
        e["expires_at"] = time.time() - 1
        update(db, eid, e)
    assert "evidence_expired" in decision(governed)["reasons"]
    # A new real evaluation can refresh evidence; a revoked latest result never falls back.
    evaluate(governed)
    post("/evidence-resources/evidence/" + decision(governed)["evidence_id"] + "/revoke", {})
    assert "evidence_revoked" in decision(governed)["reasons"]
    source = nodes[0].config["datasets"][0]["path"]
    with open(source, "a") as f:
        f.write("new-subject,test,0.2,1\n")
    nodes[0].heartbeat()
    assert "dataset_changed" in decision(governed)["reasons"]


def test_per_site_checks_budget_and_no_skipping_failure(governed):
    s, post, _, _, scope, body = governed
    c, h, r, m, nodes, app, path = s
    strict = post(
        "/scopes",
        {**body, "name": "Strict", "rules": [{"metric": "accuracy", "operator": "gte", "threshold": 0.9}]},
    )
    small = post("/validation-plans", {"name": "Budget too small", "scope_ids": [strict["id"]], "budget": 1})
    assert not small["selected"] and small["excluded"][0]["reason"] == "budget_exceeded"
    assert c.post(r + "/validation-plans/" + small["id"] + "/execute", headers=h, json={}).status_code == 409
    g = (s, post, governed[2], governed[3], strict, body)
    evaluate(g)
    assert "criteria_not_met" in decision(g)["reasons"]
    ws = c.get(r + "/evidence-workspace", headers=h).json()
    assert len(ws["evidence"][0]["checks"]) == 5
    assert all(not x["passed"] for x in ws["evidence"][0]["checks"] if x["metric"] == "accuracy")
    assert ws["graph"]["edges"]


def test_scope_binding_and_project_policy(governed):
    s, post, _, _, scope, body = governed
    c, h, r, m, nodes, app, path = s
    run = {
        "name": "bad binding",
        "operation": "evaluate",
        "model_id": m["id"],
        "node_ids": [nodes[0].config["node_id"]],
        "dataset_id": "test-data",
        "scope_id": scope["id"],
    }
    assert c.post(r + "/runs", headers=h, json=run).status_code == 409
    unmanaged = post(
        "/deployments", {"name": "legacy", "model_id": m["id"], "node_ids": [nodes[0].config["node_id"]]}
    )
    response = c.put(r + "/governance-policy", headers=h, json={"require_evidence": True})
    assert response.status_code == 200
    assert c.get("/api/node/deployments/" + unmanaged["id"], headers=nodes[0].headers).status_code == 409
    assert (
        c.post(
            r + "/deployments",
            headers=h,
            json={"name": "bypass", "model_id": m["id"], "node_ids": body["node_ids"]},
        ).status_code
        == 409
    )
    evaluate(governed)
    assert (
        post(
            "/deployments",
            {"name": "allowed", "model_id": m["id"], "node_ids": body["node_ids"], "scope_id": scope["id"]},
        )["scope_id"]
        == scope["id"]
    )


def test_roles_cross_project_and_local_binding(governed):
    s, post, _, _, scope, body = governed
    c, h, r, m, nodes, app, path = s
    reader = post("/tokens", {"name": "reader", "role": "reader"})
    rh = {"Authorization": "Bearer " + reader["token"]}
    assert c.post(r + "/scopes", headers=rh, json=body).status_code == 403
    assert c.get(r + "/evidence-workspace", headers=rh).status_code == 200
    other = c.post("/api/projects", headers=h, json={"name": "Other"}).json()["id"]
    assert (
        c.get("/api/projects/" + other + "/scopes/" + scope["id"] + "/decision", headers=h).status_code == 404
    )
    plan = post("/validation-plans", {"name": "Stale", "scope_ids": [scope["id"]], "budget": 2})
    nodes[0].config["datasets"][0]["measurement_id"] = "changed"
    nodes[0].heartbeat()
    assert c.post(r + "/validation-plans/" + plan["id"] + "/execute", headers=h, json={}).status_code == 409
    assert not c.get(r + "/runs", headers=h).json()


def test_pooled_pass_cannot_hide_failed_node(governed):
    import csv

    s, post, _, _, scope, _ = governed
    for i, node in enumerate(s[4]):
        path = node.config["datasets"][0]["path"]
        with open(path) as f:
            rows = list(csv.reader(f))
        for row in rows[1:]:
            if row[1] == "test":
                row[-1] = str(i)
        with open(path, "w") as f:
            csv.writer(f).writerows(rows)
        node.heartbeat()
    evaluate(governed)
    c, h, r, *_ = s
    e = c.get(r + "/evidence-workspace", headers=h).json()["evidence"][0]
    assert e["summary"]["accuracy"] == 0.5
    assert not e["passed"]
    assert "criteria_not_met" in decision(governed)["reasons"]


def test_unknown_fields_and_fake_evidence_rejected(governed):
    s, post, _, _, scope, body = governed
    c, h, r, *_ = s
    assert c.post(r + "/scopes", headers=h, json={**body, "passed": True}).status_code == 422
    assert (
        c.post(r + "/evidence", headers=h, json={"scope_id": scope["id"], "passed": True}).status_code == 404
    )
    assert (
        c.post(
            r + "/validation-plans",
            headers=h,
            json={"name": "Duplicate", "scope_ids": [scope["id"], scope["id"]], "budget": 2},
        ).status_code
        == 422
    )


@pytest.mark.parametrize("mutation", ["bytes", "missing", "binding"])
def test_local_changes_fail_before_heartbeat(governed, mutation):
    from pathlib import Path

    s, post, measurement, cohort, scope, _ = governed
    evaluate(governed)
    node = s[4][0]
    deployment = post(
        "/deployments",
        {
            "name": "local-freshness",
            "model_id": s[3]["id"],
            "node_ids": [n.config["node_id"] for n in s[4]],
            "scope_id": scope["id"],
        },
    )
    client = TestClient(create_serving_app(node, "a" * 40))

    def predict():
        return client.post(
            "/predict/" + deployment["id"],
            headers={"Authorization": "Bearer " + "a" * 40},
            json={"features": {"x": 0.2}, "measurement_id": measurement["id"], "cohort_id": cohort["id"]},
        )

    assert predict().status_code == 200
    source = node.datasets["test-data"]
    path = Path(source["path"])
    original = path.read_bytes()
    if mutation == "bytes":
        path.write_bytes(original + b"new-subject,test,0.2,1\n")
    elif mutation == "missing":
        path.unlink()
    else:
        source["measurement_id"] = "unreported-new-context"
    assert decision(governed)["status"] == "eligible"  # controller has not heard the change
    assert predict().status_code == 503
    path.write_bytes(original)
    source["measurement_id"] = measurement["id"]
    assert predict().status_code == 200
