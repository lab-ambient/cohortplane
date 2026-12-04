"""HTTP adapter for the evidence engine; shares gateway authentication and transactions."""

from fastapi import Depends

from cohortplane.control import evidence as engine
from cohortplane.control.service import fail, object_row, objects, update
from cohortplane.control.store import Store
from cohortplane.evidence_contracts import (
    CohortInput,
    GovernanceInput,
    MeasurementInput,
    PlanInput,
    ScopeInput,
)


def install(app, store, auth, require):
    def guard(who, pid, role="reader"):
        require(who, pid, role)
        with store.read() as db:
            if not db.execute("SELECT 1 FROM projects WHERE id=?", (pid,)).fetchone():
                fail(404, "not_found")

    @app.put("/api/projects/{pid}/governance-policy")
    def governance_policy(pid: str, body: GovernanceInput, who=Depends(auth)):
        guard(who, pid, "admin")
        with store.tx() as db:
            oid = Store.put(db, pid, "governance", body.model_dump())
            Store.audit(db, pid, who["id"], "governance.updated", oid, body.model_dump())
            return engine.governance(db, pid)

    @app.get("/api/projects/{pid}/evidence-workspace")
    def workspace(pid: str, who=Depends(auth)):
        guard(who, pid)
        with store.read() as db:
            result = {k: objects(db, pid, k) for k in ["measurement", "cohort", "scope", "evidence", "plan"]}
            result["governance"] = engine.governance(db, pid)
            result["decisions"] = [engine.assess(db, pid, s["id"]) for s in result["scope"]]
            result["graph"] = engine.graph(db, pid)
            for plan in result["plan"]:
                states = [object_row(db, pid, "run", rid)["status"] for rid in plan["run_ids"]]
                plan["execution_status"] = (
                    "failed"
                    if any(s in ["failed", "cancelled"] for s in states)
                    else "succeeded"
                    if states and all(s == "succeeded" for s in states)
                    else "running"
                    if states
                    else "draft"
                )
            return result

    @app.post("/api/projects/{pid}/measurements", status_code=201)
    def measurement(pid: str, body: MeasurementInput, who=Depends(auth)):
        guard(who, pid, "admin")
        with store.tx() as db:
            return engine.revision(db, pid, who["id"], "measurement", body)

    @app.post("/api/projects/{pid}/cohorts", status_code=201)
    def cohort(pid: str, body: CohortInput, who=Depends(auth)):
        guard(who, pid, "admin")
        with store.tx() as db:
            return engine.revision(db, pid, who["id"], "cohort", body)

    @app.post("/api/projects/{pid}/scopes", status_code=201)
    def scope(pid: str, body: ScopeInput, who=Depends(auth)):
        guard(who, pid, "admin")
        with store.tx() as db:
            return engine.add_scope(db, pid, who["id"], body)

    @app.get("/api/projects/{pid}/scopes/{sid}/decision")
    def decision(pid: str, sid: str, who=Depends(auth)):
        guard(who, pid)
        with store.read() as db:
            return engine.assess(db, pid, sid)

    @app.post("/api/projects/{pid}/validation-plans", status_code=201)
    def plan(pid: str, body: PlanInput, who=Depends(auth)):
        guard(who, pid, "operator")
        with store.tx() as db:
            return engine.make_plan(db, pid, who["id"], body)

    @app.post("/api/projects/{pid}/validation-plans/{plan_id}/execute")
    def execute(pid: str, plan_id: str, who=Depends(auth)):
        guard(who, pid, "operator")
        with store.tx() as db:
            return engine.execute_plan(db, pid, who["id"], plan_id)

    @app.post("/api/projects/{pid}/evidence-resources/{kind}/{oid}/revoke")
    def revoke(pid: str, kind: str, oid: str, who=Depends(auth)):
        guard(who, pid, "admin")
        if kind not in ["measurement", "cohort", "scope", "evidence"]:
            fail(404, "not_found")
        with store.tx() as db:
            obj = object_row(db, pid, kind, oid)
            obj["revoked"] = True
            update(db, oid, obj)
            Store.audit(db, pid, who["id"], kind + ".revoked", oid)
            return {"revoked": True}
