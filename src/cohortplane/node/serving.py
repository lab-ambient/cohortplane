import secrets

import httpx
from fastapi import FastAPI, Header, HTTPException

from cohortplane.contracts import PredictionInput, digest, parse_model
from cohortplane.node.kernels import NodeRefusal, load_dataset, probability


def create_serving_app(node, inference_token):
    if len(inference_token) < 32:
        raise ValueError("A separate inference credential of at least 32 characters is required")
    app = FastAPI(title="Cohortplane node-local inference", docs_url=None, redoc_url=None)

    @app.get("/healthz")
    def health():
        return {"status": "ok"}

    @app.post("/freshness/{deployment}")
    def request_freshness(deployment: str, authorization: str = Header(default="")):
        if not secrets.compare_digest(authorization, "Bearer " + inference_token):
            raise HTTPException(401, "credential_invalid")
        if not node.config["policy"].get("allow_serving", False):
            raise HTTPException(403, "serving_disabled")
        try:
            return node.request("POST", f"/api/node/deployments/{deployment}/freshness")
        except httpx.HTTPError as exc:
            raise HTTPException(503, "freshness_unavailable") from exc

    @app.get("/freshness/{deployment}/{check_id}")
    def freshness_status(deployment: str, check_id: str, authorization: str = Header(default="")):
        if not secrets.compare_digest(authorization, "Bearer " + inference_token):
            raise HTTPException(401, "credential_invalid")
        try:
            return node.request("GET", f"/api/node/deployments/{deployment}/freshness/{check_id}")
        except httpx.HTTPError as exc:
            raise HTTPException(503, "freshness_unavailable") from exc

    @app.post("/predict/{deployment}")
    def predict(deployment: str, body: PredictionInput, authorization: str = Header(default="")):
        if not secrets.compare_digest(authorization, "Bearer " + inference_token):
            raise HTTPException(401, "credential_invalid")
        if not node.config["policy"].get("allow_serving", False):
            raise HTTPException(403, "serving_disabled")
        try:
            # Resolve each time: revoked deployments and credentials fail closed.
            registered = node.request(
                "POST" if body.freshness_id else "GET",
                f"/api/node/deployments/{deployment}" + ("/authorize" if body.freshness_id else ""),
                params={"freshness_id": body.freshness_id} if body.freshness_id else {},
            )
        except httpx.HTTPError as exc:
            raise HTTPException(503, "deployment_unavailable") from exc
        gate = registered.get("evidence_gate", {"status": "unmanaged"})
        if gate["status"] != "unmanaged":
            if gate["status"] != "eligible" or any(
                getattr(body, k) != gate[k] for k in ["measurement_id", "cohort_id"]
            ):
                raise HTTPException(409, "input_context_not_supported")
        model = parse_model(registered["spec"]).model_dump()
        if digest(model) != registered["digest"] or set(body.features) != set(model["features"]):
            raise HTTPException(422, "feature_schema_mismatch")
        if gate["status"] != "unmanaged":
            # Check the local snapshot now, including changes not yet heartbeated.
            # This cannot attest another node's data or a malicious administrator.
            source = node.datasets.get(gate.get("dataset_id"))
            if (
                source is None
                or not gate.get("dataset_version")
                or source["features"] != model["features"]
                or any(source.get(k) != gate.get(k) for k in ("measurement_id", "cohort_id"))
            ):
                raise HTTPException(503, "local_evidence_binding_unavailable")
            try:
                load_dataset(source["path"], source["features"], gate["dataset_version"])
            except (NodeRefusal, OSError) as exc:
                raise HTTPException(503, "local_evidence_dataset_unavailable") from exc
        values = [body.features[f] for f in model["features"]]
        try:
            p = (
                node.onnx_runtime.prepare(model)(values)
                if model["kind"] == "onnx-binary-v1"
                else probability(model, values)
            )
        except NodeRefusal as exc:
            raise HTTPException(503, "model_artifact_unavailable") from exc
        return {
            "evidence_gate": gate,
            "probability": p,
            "prediction": int(p >= model["threshold"]),
            "model_id": registered["model_id"],
            "model_digest": registered["digest"],
            "deployment_id": deployment,
        }

    return app
