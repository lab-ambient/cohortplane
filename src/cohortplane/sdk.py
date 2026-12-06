"""Small synchronous SDK. HTTP contracts remain the integration boundary."""

import httpx


class Client:
    def __init__(self, url, token, project=None):
        self.project = project
        self.http = httpx.Client(
            base_url=url.rstrip("/"),
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
            follow_redirects=False,
        )

    def close(self):
        self.http.close()

    def request(self, method, path, **kwargs):
        response = self.http.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json()

    def list_projects(self):
        return self.request("GET", "/api/projects")

    def create_project(self, name):
        return self.request("POST", "/api/projects", json={"name": name})

    def resource(self, kind):
        if not self.project:
            raise ValueError("Select a project first")
        return f"/api/projects/{self.project}/{kind}"

    def list(self, kind):
        return self.request("GET", self.resource(kind))

    def register_model(self, name, spec):
        return self.request("POST", self.resource("models"), json={"name": name, "spec": spec})

    def enroll(self, name):
        return self.request("POST", self.resource("nodes"), json={"name": name})

    def submit(self, spec, idempotency_key):
        return self.request(
            "POST", self.resource("runs"), json=spec, headers={"Idempotency-Key": idempotency_key}
        )

    def run(self, run_id):
        return self.request("GET", self.resource("runs/" + run_id))

    def cancel(self, run_id):
        return self.request("POST", self.resource(f"runs/{run_id}/cancel"))

    def deploy(self, name, model_id, node_ids, scope_id=None):
        return self.request(
            "POST",
            self.resource("deployments"),
            json={"name": name, "model_id": model_id, "node_ids": node_ids, "scope_id": scope_id},
        )

    def evidence_workspace(self):
        return self.request("GET", self.resource("evidence-workspace"))

    def register_measurement(self, spec):
        return self.request("POST", self.resource("measurements"), json=spec)

    def register_cohort(self, spec):
        return self.request("POST", self.resource("cohorts"), json=spec)

    def register_scope(self, spec):
        return self.request("POST", self.resource("scopes"), json=spec)

    def capability_decision(self, scope_id):
        return self.request("GET", self.resource(f"scopes/{scope_id}/decision"))

    def plan_validation(self, name, scope_ids, budget):
        return self.request(
            "POST",
            self.resource("validation-plans"),
            json={"name": name, "scope_ids": scope_ids, "budget": budget},
        )

    def execute_plan(self, plan_id):
        return self.request("POST", self.resource(f"validation-plans/{plan_id}/execute"))

    def set_governance(self, require_evidence):
        return self.request(
            "PUT", self.resource("governance-policy"), json={"require_evidence": require_evidence}
        )

    def revoke_evidence_resource(self, kind, oid):
        if kind not in {"measurement", "cohort", "scope", "evidence"}:
            raise ValueError("Unsupported evidence resource")
        return self.request("POST", self.resource(f"evidence-resources/{kind}/{oid}/revoke"))


class FreshnessError(RuntimeError):
    """Actionable check state without raw records or automatic bypass/reselection."""

    def __init__(self, state):
        self.state = state
        blocked = [
            n["node_id"] + ":" + n["state"] for n in state.get("nodes", []) if n["state"] != "confirmed"
        ]
        super().__init__(
            "Freshness " + state["status"] + (" (" + ", ".join(blocked) + ")" if blocked else "")
        )


class FreshnessTimeoutError(FreshnessError, TimeoutError):
    """Keep existing TimeoutError handlers working while exposing peer diagnostics."""


class InferenceClient(Client):
    """Connect to a node with its separate inference credential, not controller credentials."""

    def predict_fresh(self, deployment, features, measurement_id, cohort_id, *, timeout=30):
        import time
        from urllib.parse import quote

        if type(timeout) not in (int, float) or not 0 < timeout <= 30:
            raise ValueError("Freshness wait timeout must be in (0, 30]")
        did = quote(deployment, safe="")
        deadline = time.monotonic() + timeout
        check = self.request("POST", f"/freshness/{did}", timeout=timeout)
        status = {**check, "status": "pending"}
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise FreshnessTimeoutError({**status, "status": "client_timeout"})
            status = self.request("GET", f"/freshness/{did}/{quote(check['id'], safe='')}", timeout=remaining)
            if status["status"] == "ready":
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise FreshnessTimeoutError({**status, "status": "client_timeout"})
                return self.request(
                    "POST",
                    f"/predict/{did}",
                    timeout=remaining,
                    json={
                        "features": features,
                        "measurement_id": measurement_id,
                        "cohort_id": cohort_id,
                        "freshness_id": check["id"],
                    },
                )
            if status["status"] != "pending":
                raise FreshnessError(status)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise FreshnessTimeoutError({**status, "status": "client_timeout"})
            time.sleep(min(0.1, remaining))
