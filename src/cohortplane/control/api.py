import json
import time
from pathlib import Path

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from cohortplane.contracts import (
    APPS,
    Completion,
    DeploymentInput,
    Failure,
    Heartbeat,
    LeaseRenewal,
    NodeInput,
    ProjectInput,
    RegisterModel,
    RunInput,
    TokenInput,
)
from cohortplane.control.service import (
    advance,
    claim,
    complete,
    create_run,
    enabled,
    fail,
    object_row,
    objects,
    owned_job,
    reap,
    register_model,
    update,
)
from cohortplane.control.store import Store, new_id, token_hash
from cohortplane.identity import public_key, signing_key


def create_app(path):
    store = Store(path)
    with store.tx() as db:
        key = signing_key(db)
    app = FastAPI(title="Cohortplane", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.store = store

    @app.middleware("http")
    async def perimeter(request: Request, call_next):
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("origin")
            if origin and origin != str(request.base_url).rstrip("/"):
                return JSONResponse({"detail": "origin_denied"}, status_code=403)
            size = request.headers.get("content-length", "0")
            if not size.isdigit() or int(size) > 65536:
                return JSONResponse({"detail": "body_too_large"}, status_code=413)
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 65536:
                    return JSONResponse({"detail": "body_too_large"}, status_code=413)
            request._body = bytes(body)
        response = await call_next(request)
        response.headers.update(
            {
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "no-store",
            }
        )
        if not request.url.path.startswith("/api/docs"):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; "
                "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
            )
        return response

    def auth(authorization: str = Header(default="")):
        if not authorization.startswith("Bearer "):
            fail(401, "credential_required")
        with store.read() as db:
            row = db.execute(
                "SELECT * FROM tokens WHERE hash=? AND revoked=0", (token_hash(authorization[7:]),)
            ).fetchone()
            if not row:
                fail(401, "credential_invalid")
            return dict(row)

    def require(who, project, role="reader"):
        if who["role"] == "owner":
            return
        rank = {"reader": 0, "operator": 1, "admin": 2}
        if who["project"] != project or rank.get(who["role"], -1) < rank[role]:
            fail(403, "permission_denied")

    def node_identity(who):
        if who["role"] != "node" or not who["node"]:
            fail(403, "node_credential_required")
        return who["project"], who["node"]

    from cohortplane.control.evidence_api import install

    install(app, store, auth, require)
    from cohortplane.control.freshness import install as install_freshness

    install_freshness(app, store, auth, node_identity)

    @app.get("/healthz")
    def health():
        return {"status": "ok", "version": "0.1.0"}

    @app.get("/api/me")
    def me(who=Depends(auth)):
        return {k: who[k] for k in ["id", "project", "role", "name"]}

    @app.get("/api/projects")
    def projects(who=Depends(auth)):
        if who["role"] == "node":
            fail(403, "permission_denied")
        with store.read() as db:
            rows = db.execute("SELECT * FROM projects ORDER BY created").fetchall()
            return [dict(r) for r in rows if who["role"] == "owner" or r["id"] == who["project"]]

    @app.post("/api/projects", status_code=201)
    def add_project(body: ProjectInput, who=Depends(auth)):
        if who["role"] != "owner":
            fail(403, "owner_required")
        with store.tx() as db:
            pid = new_id("project")
            db.execute("INSERT INTO projects VALUES (?,?,?)", (pid, body.name, time.time()))
            for aid in APPS:
                Store.put(db, pid, "app", {"app": aid, "enabled": True})
            Store.audit(db, pid, who["id"], "project.created", pid)
            return {"id": pid, "name": body.name}

    @app.get("/api/projects/{pid}/tokens")
    def tokens(pid: str, who=Depends(auth)):
        require(who, pid, "admin")
        with store.read() as db:
            return [
                dict(r)
                for r in db.execute("SELECT id,name,role,node,revoked FROM tokens WHERE project=?", (pid,))
            ]

    @app.post("/api/projects/{pid}/tokens", status_code=201)
    def issue(pid: str, body: TokenInput, who=Depends(auth)):
        require(who, pid, "admin")
        with store.tx() as db:
            if not db.execute("SELECT 1 FROM projects WHERE id=?", (pid,)).fetchone():
                fail(404, "not_found")
            result = Store.issue(db, pid, body.role, body.name)
            Store.audit(db, pid, who["id"], "credential.issued", result["id"], {"role": body.role})
            return result

    @app.delete("/api/projects/{pid}/tokens/{tid}")
    def revoke(pid: str, tid: str, who=Depends(auth)):
        require(who, pid, "admin")
        with store.tx() as db:
            if not db.execute("UPDATE tokens SET revoked=1 WHERE id=? AND project=?", (tid, pid)).rowcount:
                fail(404, "not_found")
            Store.audit(db, pid, who["id"], "credential.revoked", tid)
        return {"revoked": True}

    @app.get("/api/projects/{pid}/apps")
    def apps(pid: str, who=Depends(auth)):
        require(who, pid)
        with store.read() as db:
            return [{**x, **APPS[x["app"]]} for x in objects(db, pid, "app")]

    @app.put("/api/projects/{pid}/apps/{aid}/{state}")
    def app_state(pid: str, aid: str, state: str, who=Depends(auth)):
        require(who, pid, "admin")
        if state not in {"enable", "disable"} or aid not in APPS:
            fail(404, "not_found")
        with store.tx() as db:
            row = next((x for x in objects(db, pid, "app") if x["app"] == aid), None)
            if not row:
                fail(404, "not_found")
            row["enabled"] = state == "enable"
            update(db, row["id"], row)
            Store.audit(db, pid, who["id"], "app." + state, aid)
        return {"enabled": state == "enable"}

    @app.get("/api/projects/{pid}/nodes")
    def nodes(pid: str, who=Depends(auth)):
        require(who, pid)
        with store.read() as db:
            return [
                {**n, "online": n["enabled"] and time.time() - n.get("seen", 0) < 120}
                for n in objects(db, pid, "node")
            ]

    @app.post("/api/projects/{pid}/nodes", status_code=201)
    def enroll(pid: str, body: NodeInput, who=Depends(auth)):
        require(who, pid, "admin")
        with store.tx() as db:
            if not db.execute("SELECT 1 FROM projects WHERE id=?", (pid,)).fetchone():
                fail(404, "not_found")
            nid = Store.put(
                db,
                pid,
                "node",
                {"name": body.name, "enabled": True, "seen": 0, "datasets": [], "kernels": []},
            )
            credential = Store.issue(db, pid, "node", body.name, nid)
            Store.audit(db, pid, who["id"], "node.enrolled", nid)
            return {"node_id": nid, "project": pid, "public_key": public_key(key), **credential}

    @app.put("/api/projects/{pid}/nodes/{nid}/{state}")
    def node_state(pid: str, nid: str, state: str, who=Depends(auth)):
        require(who, pid, "admin")
        if state not in {"enable", "disable"}:
            fail(404, "not_found")
        with store.tx() as db:
            n = object_row(db, pid, "node", nid)
            n["enabled"] = state == "enable"
            update(db, nid, n)
            Store.audit(db, pid, who["id"], "node." + state, nid)
        return {"enabled": state == "enable"}

    @app.post("/api/node/heartbeat")
    def heartbeat(body: Heartbeat, who=Depends(auth)):
        pid, nid = node_identity(who)
        with store.tx() as db:
            n = object_row(db, pid, "node", nid)
            if not n["enabled"]:
                fail(403, "node_disabled")
            n.update(body.model_dump())
            n["seen"] = time.time()
            update(db, nid, n)
        return {"accepted": True}

    @app.post("/api/node/claim")
    def next_job(who=Depends(auth)):
        pid, nid = node_identity(who)
        with store.tx() as db:
            return {"lease": claim(db, pid, nid, key)}

    @app.post("/api/node/jobs/{jid}/complete")
    def done(jid: str, body: Completion, who=Depends(auth)):
        pid, nid = node_identity(who)
        with store.tx() as db:
            complete(db, pid, nid, jid, body)
        return {"accepted": True}

    @app.post("/api/node/jobs/{jid}/renew")
    def renew(jid: str, body: LeaseRenewal, who=Depends(auth)):
        pid, nid = node_identity(who)
        with store.tx() as db:
            j = owned_job(db, pid, nid, jid, body.lease_id)
            if j["status"] != "leased":
                fail(409, "lease_inactive")
            db.execute("UPDATE jobs SET deadline=? WHERE id=?", (time.time() + 120, jid))
        return {"renewed": True}

    @app.post("/api/node/jobs/{jid}/fail")
    def job_failure(jid: str, body: Failure, who=Depends(auth)):
        pid, nid = node_identity(who)
        with store.tx() as db:
            j = owned_job(db, pid, nid, jid, body.lease_id)
            if j["status"] != "leased":
                fail(409, "lease_inactive")
            state = "queued" if body.code == "execution_failed" and j["attempts"] < 3 else "failed"
            db.execute("UPDATE jobs SET status=?,error=?,lease=NULL WHERE id=?", (state, body.code, jid))
            Store.audit(db, pid, nid, "job.failed", jid, {"code": body.code, "status": state})
            advance(db, pid, j["run"])
        return {"status": state}

    @app.get("/api/projects/{pid}/models")
    def models(pid: str, who=Depends(auth)):
        require(who, pid)
        with store.read() as db:
            return objects(db, pid, "model")

    @app.post("/api/projects/{pid}/models", status_code=201)
    def add_model(pid: str, body: RegisterModel, who=Depends(auth)):
        require(who, pid, "operator")
        with store.tx() as db:
            mid = register_model(db, pid, body.name, body.spec.model_dump())
            Store.audit(db, pid, who["id"], "model.registered", mid)
            return object_row(db, pid, "model", mid)

    @app.get("/api/projects/{pid}/runs")
    def runs(pid: str, who=Depends(auth)):
        require(who, pid)
        with store.tx() as db:
            reap(db)
            return objects(db, pid, "run")

    @app.post("/api/projects/{pid}/runs", status_code=201)
    def start(
        pid: str, body: RunInput, idempotency_key: str | None = Header(default=None), who=Depends(auth)
    ):
        require(who, pid, "operator")
        with store.tx() as db:
            rid = create_run(db, pid, who["id"], body, idempotency_key)
            return object_row(db, pid, "run", rid)

    @app.get("/api/projects/{pid}/runs/{rid}")
    def run_detail(pid: str, rid: str, who=Depends(auth)):
        require(who, pid)
        with store.tx() as db:
            reap(db)
            run = object_row(db, pid, "run", rid)
            run["jobs"] = [
                {k: row[k] for k in ["id", "node", "round", "status", "attempts", "error"]}
                | {"result": json.loads(row["result"]) if row["result"] else None}
                for row in db.execute("SELECT * FROM jobs WHERE run=? ORDER BY round,node", (rid,))
            ]
            return run

    @app.post("/api/projects/{pid}/runs/{rid}/{action}")
    def run_action(pid: str, rid: str, action: str, who=Depends(auth)):
        require(who, pid, "operator")
        with store.tx() as db:
            run = object_row(db, pid, "run", rid)
            if action == "cancel" and run["status"] in {"running", "failed"}:
                run["status"] = "cancelled"
                db.execute(
                    "UPDATE jobs SET status='cancelled',lease=NULL "
                    "WHERE run=? AND status IN ('queued','leased')",
                    (rid,),
                )
            elif action == "retry" and run["status"] == "failed":
                run["status"] = "running"
                db.execute(
                    "UPDATE jobs SET status='queued',attempts=0,lease=NULL,error=NULL "
                    "WHERE run=? AND status='failed'",
                    (rid,),
                )
            else:
                fail(409, "invalid_transition")
            update(db, rid, run)
            Store.audit(db, pid, who["id"], "run." + action, rid)
        return {"status": run["status"]}

    @app.get("/api/projects/{pid}/deployments")
    def deployments(pid: str, who=Depends(auth)):
        require(who, pid)
        with store.read() as db:
            return objects(db, pid, "deployment")

    @app.post("/api/projects/{pid}/deployments", status_code=201)
    def deploy(pid: str, body: DeploymentInput, who=Depends(auth)):
        require(who, pid, "operator")
        with store.tx() as db:
            if not enabled(db, pid, "deploy"):
                fail(403, "app_disabled")
            model = object_row(db, pid, "model", body.model_id)
            for nid in body.node_ids:
                object_row(db, pid, "node", nid)
            from cohortplane.control.evidence import governance

            if governance(db, pid)["require_evidence"] and not body.scope_id:
                fail(409, "governed_deployment_required")
            if body.scope_id:
                from cohortplane.control.evidence import assess

                scope = object_row(db, pid, "scope", body.scope_id)
                if scope["model_id"] != body.model_id or not set(body.node_ids) <= set(scope["node_ids"]):
                    fail(409, "scope_deployment_mismatch")
                if assess(db, pid, body.scope_id)["status"] != "eligible":
                    fail(409, "evidence_required")
            did = Store.put(
                db,
                pid,
                "deployment",
                {**body.model_dump(), "spec": model["spec"], "digest": model["digest"], "active": True},
            )
            Store.audit(db, pid, who["id"], "deployment.created", did)
            return object_row(db, pid, "deployment", did)

    @app.delete("/api/projects/{pid}/deployments/{did}")
    def undeploy(pid: str, did: str, who=Depends(auth)):
        require(who, pid, "operator")
        with store.tx() as db:
            d = object_row(db, pid, "deployment", did)
            d["active"] = False
            update(db, did, d)
            Store.audit(db, pid, who["id"], "deployment.revoked", did)
        return {"active": False}

    @app.get("/api/node/deployments/{did}")
    @app.post("/api/node/deployments/{did}/authorize")
    def resolve(did: str, request: Request, freshness_id: str | None = None, who=Depends(auth)):
        pid, nid = node_identity(who)
        if freshness_id is not None and (request.method != "POST" or not 1 <= len(freshness_id) <= 80):
            fail(400, "freshness_requires_post_authorization")
        with store.tx() if freshness_id else store.read() as db:
            d = object_row(db, pid, "deployment", did)
            n = object_row(db, pid, "node", nid)
            if (
                not n["enabled"]
                or not d["active"]
                or nid not in d["node_ids"]
                or not enabled(db, pid, "deploy")
            ):
                fail(403, "deployment_unavailable")
            from cohortplane.control.evidence import governance

            if governance(db, pid)["require_evidence"] and not d.get("scope_id"):
                fail(409, "governed_deployment_required")
            if d.get("scope_id"):
                from cohortplane.control.evidence import assess

                decision = assess(db, pid, d["scope_id"])
                if decision["status"] != "eligible":
                    fail(409, "evidence_blocked: " + ", ".join(decision["reasons"]))
                scope = object_row(db, pid, "scope", d["scope_id"])
                if scope.get("freshness_max_age_seconds") is not None and not freshness_id:
                    fail(409, "freshness_confirmation_required")
                if freshness_id:
                    from cohortplane.control.freshness import consume

                    consume(db, pid, nid, did, decision["evidence_id"], freshness_id)
                d["evidence_gate"] = {
                    **decision,
                    **({"freshness_id": freshness_id} if freshness_id else {}),
                    "measurement_id": scope["measurement_id"],
                    "cohort_id": scope["cohort_id"],
                    "dataset_id": scope["dataset_id"],
                    "dataset_version": object_row(db, pid, "evidence", decision["evidence_id"])["datasets"][
                        nid
                    ],
                }
            else:
                d["evidence_gate"] = {"status": "unmanaged"}
            return d

    @app.get("/api/projects/{pid}/audit")
    def audit(pid: str, after: int = 0, who=Depends(auth)):
        require(who, pid)
        with store.read() as db:
            return [
                dict(r) | {"detail": json.loads(r["detail"])}
                for r in db.execute(
                    "SELECT * FROM audit WHERE project=? AND seq>? ORDER BY seq LIMIT 500", (pid, after)
                )
            ]

    assets = Path(__file__).resolve().parents[1] / "console"
    app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/", include_in_schema=False)
    def console():
        return FileResponse(assets / "index.html")

    return app
