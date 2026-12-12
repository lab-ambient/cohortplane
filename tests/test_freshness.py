from pathlib import Path

from fastapi.testclient import TestClient
from test_evidence import decision, evaluate, governed  # noqa: F401
from test_platform import system  # noqa: F401

from cohortplane.node.serving import create_serving_app


def setup(g):
    s, post, measure, cohort, _, body = g
    scope = post("/scopes", {**body, "name": "Fresh scope", "freshness_max_age_seconds": 5})
    g = (s, post, measure, cohort, scope, body)
    evaluate(g)
    deployment = post(
        "/deployments",
        {
            "name": "fresh",
            "model_id": s[3]["id"],
            "node_ids": [n.config["node_id"] for n in s[4]],
            "scope_id": scope["id"],
        },
    )
    client = TestClient(create_serving_app(s[4][0], "x" * 40))
    client.headers["Authorization"] = "Bearer " + "x" * 40
    payload = {"features": {"x": 0.2}, "measurement_id": measure["id"], "cohort_id": cohort["id"]}
    return g, s[4], client, deployment["id"], payload


def test_cross_node_change_without_heartbeat_blocks(governed):  # noqa: F811
    g, nodes, c, did, payload = setup(governed)
    assert c.post(f"/predict/{did}", json=payload).status_code == 503
    cid = c.post(f"/freshness/{did}").json()["id"]
    nodes[0].confirm_freshness()
    assert c.get(f"/freshness/{did}/{cid}").json()["status"] == "pending"
    assert c.post(f"/predict/{did}", json={**payload, "freshness_id": cid}).status_code == 503
    path = Path(next(iter(nodes[1].datasets.values()))["path"])
    original = path.read_bytes()
    path.write_bytes(original + b"\n")
    nodes[1].confirm_freshness()
    assert decision(g)["status"] == "eligible"
    assert c.get(f"/freshness/{did}/{cid}").json()["status"] == "failed"
    assert c.post(f"/predict/{did}", json={**payload, "freshness_id": cid}).status_code == 503
    path.write_bytes(original)
    cid = c.post(f"/freshness/{did}").json()["id"]
    for node in nodes:
        node.confirm_freshness()
    assert c.get(f"/freshness/{did}/{cid}").json()["status"] == "ready"
    import httpx
    import pytest

    with pytest.raises(httpx.HTTPStatusError) as error:
        nodes[0].request("GET", f"/api/node/deployments/{did}", params={"freshness_id": cid})
    assert error.value.response.status_code == 400
    assert c.get(f"/freshness/{did}/{cid}").json()["status"] == "ready"
    assert c.post(f"/predict/{did}", json={**payload, "freshness_id": cid}).status_code == 200
    assert c.post(f"/predict/{did}", json={**payload, "freshness_id": cid}).status_code == 503


def test_expiry_and_requester_binding(governed, monkeypatch):  # noqa: F811
    import time

    _, nodes, c, did, payload = setup(governed)
    cid = c.post(f"/freshness/{did}").json()["id"]
    for node in nodes:
        node.confirm_freshness()
    other = TestClient(create_serving_app(nodes[1], "x" * 40))
    assert (
        other.post(f"/predict/{did}", headers=c.headers, json={**payload, "freshness_id": cid}).status_code
        == 503
    )
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + 6)
    assert c.get(f"/freshness/{did}/{cid}").json()["status"] == "expired"
    assert c.post(f"/predict/{did}", json={**payload, "freshness_id": cid}).status_code == 503


def test_inference_sdk_requests_confirms_and_consumes(governed):  # noqa: F811
    from cohortplane.sdk import InferenceClient

    _, nodes, http, did, payload = setup(governed)
    client = InferenceClient("http://testserver", "x" * 40)
    client.http.close()
    client.http = http
    original = client.request

    def request(method, path, **kwargs):
        if method == "GET":
            for node in nodes:
                node.confirm_freshness()
        return original(method, path, **kwargs)

    client.request = request
    result = client.predict_fresh(did, **payload, timeout=2)
    assert result
    client.close()


def test_sdk_deadline_retains_missing_peer_without_prediction(monkeypatch):
    import time

    import pytest

    from cohortplane.sdk import FreshnessError, InferenceClient

    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    client = InferenceClient("http://unused", "x" * 40)
    calls = []

    def request(method, path, **kwargs):
        calls.append((method, path))
        assert kwargs["timeout"] <= 0.2
        if method == "POST":
            assert path == "/freshness/deployment"
            return {"id": "check"}
        return {"id": "check", "status": "pending", "nodes": [{"node_id": "peer", "state": "waiting"}]}

    client.request = request
    with pytest.raises(FreshnessError) as error:
        client.predict_fresh("deployment", {}, "measurement", "cohort", timeout=0.2)
    assert isinstance(error.value, TimeoutError)
    assert error.value.state["status"] == "client_timeout"
    assert error.value.state["nodes"] == [{"node_id": "peer", "state": "waiting"}]
    assert "peer:waiting" in str(error.value)
    assert not any(path.startswith("/predict/") for _, path in calls)
    client.close()


def test_reply_delay_counts_towards_scope_budget(governed, monkeypatch):  # noqa: F811
    import time

    _, nodes, c, did, payload = setup(governed)
    start = time.time()
    monkeypatch.setattr(time, "time", lambda: start)
    cid = c.post(f"/freshness/{did}").json()["id"]
    monkeypatch.setattr(time, "time", lambda: start + 4)
    for node in nodes:
        node.confirm_freshness()
    assert c.get(f"/freshness/{did}/{cid}").json()["status"] == "ready"
    monkeypatch.setattr(time, "time", lambda: start + 5)
    assert c.get(f"/freshness/{did}/{cid}").json()["status"] == "expired"
    assert c.post(f"/predict/{did}", json={**payload, "freshness_id": cid}).status_code == 503
