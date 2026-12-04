import csv
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cohortplane.cli import initialize
from cohortplane.contracts import digest
from cohortplane.control.api import create_app
from cohortplane.identity import verify
from cohortplane.node.kernels import NodeRefusal, load_dataset
from cohortplane.node.runtime import Node
from cohortplane.node.serving import create_serving_app


@pytest.fixture
def system(tmp_path):
    initialize(tmp_path / "control.db", tmp_path / "owner.token")
    app = create_app(tmp_path / "control.db")
    client = TestClient(app)
    owner = {"Authorization": "Bearer " + (tmp_path / "owner.token").read_text()}
    project = client.post("/api/projects", headers=owner, json={"name": "Test"}).json()["id"]
    root = f"/api/projects/{project}"
    model = client.post(
        root + "/models",
        headers=owner,
        json={"name": "baseline", "spec": {"features": ["x"], "weights": [0]}},
    ).json()
    nodes = []
    for i in range(2):
        enrollment = client.post(root + "/nodes", headers=owner, json={"name": f"node {i}"}).json()
        path = tmp_path / f"data-{i}.csv"
        with path.open("w") as f:
            writer = csv.writer(f)
            writer.writerow(["subject_id", "split", "x", "label"])
            for j in range(80):
                x = (j % 10 - 5) / 5
                writer.writerow([f"{i}-{j}", "test" if j < 20 else "train", x, int(x > 0)])
        config = {
            **enrollment,
            "gateway": "http://localhost",
            "development": True,
            "journal": str(tmp_path / f"n-{i}.db"),
            "datasets": [{"id": "test-data", "features": ["x"], "path": str(path), "synthetic": True}],
            "policy": {
                "kernels": ["evaluate", "train"],
                "allow_weight_export": True,
                "allow_serving": True,
                "min_subjects": 10,
            },
        }
        node = Node(config, client)
        node.heartbeat()
        nodes.append(node)
    return client, owner, root, model, nodes, app, tmp_path


def submit(s, operation="evaluate", **kw):
    c, h, r, m, ns, _, _ = s
    return c.post(
        r + "/runs",
        headers=h,
        json={
            "name": "run",
            "operation": operation,
            "model_id": m["id"],
            "node_ids": [n.config["node_id"] for n in ns],
            "dataset_id": "test-data",
            **kw,
        },
    )


def finish(s, rid):
    c, h, r, _, ns, _, _ = s
    for _ in range(30):
        run = c.get(r + "/runs/" + rid, headers=h).json()
        if run["status"] != "running":
            return run
        for n in ns:
            n.once()
    raise AssertionError("run never completed")


def test_evaluation_training_and_local_serving(system):
    c, h, r, m, ns, _, _ = system
    baseline = finish(system, submit(system).json()["id"])
    assert baseline["summary"]["n"] == 40
    assert baseline["summary"]["accuracy"] == pytest.approx(0.4)
    trained = finish(system, submit(system, "train", rounds=3, epochs=10, learning_rate=0.5).json()["id"])
    assert trained["status"] == "succeeded"
    assert len(trained["jobs"]) == 6
    mid = trained["output_model_id"]
    evaluation = finish(system, submit(system, model_id=mid).json()["id"])
    assert evaluation["summary"]["accuracy"] > 0.9
    assert evaluation["summary"]["log_loss"] < baseline["summary"]["log_loss"]
    deployment = c.post(
        r + "/deployments",
        headers=h,
        json={"name": "test-model", "model_id": mid, "node_ids": [ns[0].config["node_id"]]},
    ).json()
    local = TestClient(create_serving_app(ns[0], "a" * 32))
    url = "/predict/" + deployment["id"]
    auth = {"Authorization": "Bearer " + "a" * 32}
    assert local.post(url, json={"features": {"x": 1}}).status_code == 401
    prediction = local.post(url, headers=auth, json={"features": {"x": 1}})
    assert prediction.status_code == 200 and prediction.json()["prediction"] == 1
    assert local.post(url, headers=auth, json={"features": {"y": 1}}).status_code == 422
    assert c.get("/api/node/deployments/" + deployment["id"], headers=ns[1].headers).status_code == 403
    c.delete(r + "/deployments/" + deployment["id"], headers=h)
    assert local.post(url, headers=auth, json={"features": {"x": 1}}).status_code == 503


def test_scope_and_revocation(system):
    c, h, r, _, ns, _, _ = system
    other = c.post("/api/projects", headers=h, json={"name": "other"}).json()["id"]
    issued = c.post(r + "/tokens", headers=h, json={"name": "read", "role": "reader"}).json()
    rh = {"Authorization": "Bearer " + issued["token"]}
    assert c.get(r + "/models", headers=rh).status_code == 200
    assert c.get("/api/projects/" + other + "/models", headers=rh).status_code == 403
    assert c.post(r + "/nodes", headers=rh, json={"name": "bad"}).status_code == 403
    assert c.get(r + "/models", headers=ns[0].headers).status_code == 403
    c.delete(r + "/tokens/" + issued["id"], headers=h)
    assert c.get(r + "/models", headers=rh).status_code == 401
    assert c.get(r + "/models", headers={"x-everyapp-identity": "forged"}).status_code == 401


def test_signatures_cancel_and_stale_leases(system):
    c, h, r, _, ns, app, _ = system
    rid = submit(system).json()["id"]
    envelope = c.post("/api/node/claim", headers=ns[0].headers).json()["lease"]
    p = verify(ns[0].config["public_key"], envelope)
    assert p["node_id"] == ns[0].config["node_id"]
    envelope["payload"]["node_id"] = "forged"
    with pytest.raises(Exception):
        verify(ns[0].config["public_key"], envelope)
    assert (
        c.post(
            "/api/node/jobs/" + p["job_id"] + "/renew",
            headers=ns[1].headers,
            json={"lease_id": p["lease_id"]},
        ).status_code
        == 404
    )
    c.post(r + "/runs/" + rid + "/cancel", headers=h)
    assert (
        c.post(
            "/api/node/jobs/" + p["job_id"] + "/renew",
            headers=ns[0].headers,
            json={"lease_id": p["lease_id"]},
        ).status_code
        == 409
    )
    assert c.post("/api/node/claim", headers=ns[1].headers).json()["lease"] is None


def test_lease_expiry_requeues_and_exhausts(system):
    c, h, r, _, ns, app, _ = system
    rid = submit(system).json()["id"]
    leases = []
    for _ in range(3):
        lease = c.post("/api/node/claim", headers=ns[0].headers).json()["lease"]["payload"]
        leases.append(lease["lease_id"])
        with app.state.store.tx() as db:
            db.execute("UPDATE jobs SET deadline=? WHERE id=?", (time.time() - 1, lease["job_id"]))
    assert len(set(leases)) == 3
    assert c.get(r + "/runs/" + rid, headers=h).json()["status"] == "failed"
    assert c.post(r + "/runs/" + rid + "/retry", headers=h).status_code == 200
    assert finish(system, rid)["status"] == "succeeded"


def test_data_change_and_local_export_policy(system):
    c, h, r, _, ns, _, _ = system
    rid = submit(system).json()["id"]
    # Change after job creation but before node execution: dataset digest is pinned.
    with Path(ns[0].config["datasets"][0]["path"]).open("a") as f:
        f.write("new,test,0,0\n")
    ns[0].once()
    run = c.get(r + "/runs/" + rid, headers=h).json()
    assert (
        run["status"] == "failed"
        and run["jobs"][0 if run["jobs"][0]["error"] else 1]["error"] == "dataset_changed"
    )
    # Separate training run fails locally when weight export is refused.
    ns[0].config["policy"]["allow_weight_export"] = False
    rid = submit(system, "train").json()["id"]
    ns[0].once()
    assert c.get(r + "/runs/" + rid, headers=h).json()["status"] == "failed"


def test_idempotency_and_app_capabilities(system):
    c, h, r, m, ns, _, _ = system
    body = {
        "name": "once",
        "operation": "evaluate",
        "model_id": m["id"],
        "node_ids": [n.config["node_id"] for n in ns],
        "dataset_id": "test-data",
    }
    headers = {**h, "Idempotency-Key": "same"}
    a = c.post(r + "/runs", headers=headers, json=body)
    b = c.post(r + "/runs", headers=headers, json=body)
    assert a.json()["id"] == b.json()["id"]
    assert c.post(r + "/runs", headers=headers, json={**body, "name": "different"}).status_code == 409
    c.put(r + "/apps/evaluation/disable", headers=h)
    assert submit(system).status_code == 403
    assert c.post("/api/node/claim", headers=ns[0].headers).json()["lease"] is None


def test_invalid_output_and_duplicate_completion(system):
    c, h, r, _, ns, app, _ = system
    rid = submit(system).json()["id"]
    lease = c.post("/api/node/claim", headers=ns[0].headers).json()["lease"]["payload"]
    result = {
        "n": 20,
        "subjects": 20,
        "tp": 8,
        "tn": 0,
        "fp": 12,
        "fn": 0,
        "brier_sum": 5,
        "loss_sum": 14,
        "dataset_version": lease["dataset_version"],
    }
    endpoint = "/api/node/jobs/" + lease["job_id"] + "/complete"
    body = {"lease_id": lease["lease_id"], "result": result}
    assert (
        c.post(
            endpoint, headers=ns[0].headers, json={**body, "result": {**result, "raw_rows": [1]}}
        ).status_code
        == 422
    )
    assert (
        c.post(endpoint, headers=ns[0].headers, json={**body, "result": {**result, "n": 21}}).status_code
        == 422
    )
    assert c.post(endpoint, headers=ns[0].headers, json=body).status_code == 200
    assert c.post(endpoint, headers=ns[0].headers, json=body).status_code == 200
    assert (
        c.post(
            endpoint, headers=ns[0].headers, json={**body, "result": {**result, "loss_sum": 15}}
        ).status_code
        == 409
    )
    ns[1].once()
    assert c.get(r + "/runs/" + rid, headers=h).json()["summary"]["n"] == 40


def test_dataset_leakage_and_finite_inputs(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("subject_id,split,x,label\na,train,1,1\na,test,0,0\n")
    with pytest.raises(NodeRefusal):
        load_dataset(p, ["x"])
    p.write_text("subject_id,split,x,label\na,test,nan,0\n")
    with pytest.raises(NodeRefusal):
        load_dataset(p, ["x"])


def test_persistence_and_audit_chain(system):
    c, h, r, _, _, app, path = system
    rid = submit(system).json()["id"]
    finish(system, rid)
    restarted = TestClient(create_app(path / "control.db"))
    assert restarted.get(r + "/runs/" + rid, headers=h).json()["status"] == "succeeded"
    previous = "0" * 64
    with app.state.store.tx() as db:
        for row in db.execute("SELECT * FROM audit ORDER BY seq"):
            assert row["prev"] == previous
            assert row["hash"] == digest(
                [
                    row["project"],
                    row["at"],
                    row["actor"],
                    row["action"],
                    row["target"],
                    json.loads(row["detail"]),
                    row["prev"],
                ]
            )
            previous = row["hash"]
        assert db.execute("SELECT hash FROM tokens LIMIT 1").fetchone()[0] not in h["Authorization"]


def test_body_origin_and_readonly_access(system):
    c, h, r, _, _, _, _ = system
    assert (
        c.post(
            r + "/nodes", headers={**h, "Origin": "https://evil.example"}, json={"name": "bad"}
        ).status_code
        == 403
    )
    assert c.post(r + "/nodes", headers=h, content="a" * 70000).status_code == 413
    assert c.get("/").headers["x-frame-options"] == "DENY"


def test_concurrent_claim_only_one_lease(system):
    from concurrent.futures import ThreadPoolExecutor

    c, _, _, _, ns, _, _ = system
    submit(system)
    with ThreadPoolExecutor(max_workers=4) as pool:
        claims = list(
            pool.map(lambda _: c.post("/api/node/claim", headers=ns[0].headers).json()["lease"], range(4))
        )
    assert sum(x is not None for x in claims) == 1


def test_node_disable_and_app_disable_gate_results(system):
    c, h, r, _, ns, _, _ = system
    submit(system)
    lease = c.post("/api/node/claim", headers=ns[0].headers).json()["lease"]["payload"]
    c.put(r + "/nodes/" + ns[0].config["node_id"] + "/disable", headers=h)
    assert c.post("/api/node/claim", headers=ns[0].headers).status_code == 403
    assert (
        c.post(
            "/api/node/jobs/" + lease["job_id"] + "/renew",
            headers=ns[0].headers,
            json={"lease_id": lease["lease_id"]},
        ).status_code
        == 403
    )
    c.put(r + "/nodes/" + ns[0].config["node_id"] + "/enable", headers=h)
    c.put(r + "/apps/evaluation/disable", headers=h)
    result = {
        "n": 20,
        "subjects": 20,
        "tp": 8,
        "tn": 0,
        "fp": 12,
        "fn": 0,
        "brier_sum": 5,
        "loss_sum": 14,
        "dataset_version": lease["dataset_version"],
    }
    assert (
        c.post(
            "/api/node/jobs/" + lease["job_id"] + "/complete",
            headers=ns[0].headers,
            json={"lease_id": lease["lease_id"], "result": result},
        ).status_code
        == 403
    )


def test_raw_records_do_not_enter_control_state(system):
    _, _, _, _, _, app, path = system
    finish(system, submit(system, "train", rounds=2).json()["id"])
    with app.state.store.tx() as db:
        objects = " ".join(row[0] for row in db.execute("SELECT body FROM objects"))
        outputs = " ".join(row[0] or "" for row in db.execute("SELECT result FROM jobs"))
    assert "subject_id" not in objects + outputs
    assert "0-77" not in objects + outputs and "1-77" not in objects + outputs
    assert (path / "control.db").stat().st_mode & 0o777 == 0o600


def test_minimum_subject_policy(system):
    c, h, r, _, ns, _, _ = system
    ns[0].config["policy"]["min_subjects"] = 100
    rid = submit(system).json()["id"]
    ns[0].once()
    result = c.get(r + "/runs/" + rid, headers=h).json()
    assert result["status"] == "failed"
    assert any(j["error"] == "policy_denied" for j in result["jobs"])
