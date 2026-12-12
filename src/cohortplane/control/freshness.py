"""On-demand, one-use cross-node snapshot confirmations. Not remote attestation."""

import time

from fastapi import Depends
from pydantic import Field

from cohortplane.contracts import Contract
from cohortplane.control.evidence import assess
from cohortplane.control.service import enabled, fail, object_row, objects, update
from cohortplane.control.store import Store


class Reply(Contract):
    ok: bool
    version: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


def deployment(db, pid, nid, did):
    d = object_row(db, pid, "deployment", did)
    node = object_row(db, pid, "node", nid)
    if not node["enabled"] or not d["active"] or nid not in d["node_ids"] or not enabled(db, pid, "deploy"):
        fail(403, "deployment_unavailable")
    if not d.get("scope_id"):
        fail(409, "freshness_requires_scoped_deployment")
    decision = assess(db, pid, d["scope_id"])
    if decision["status"] != "eligible":
        fail(409, "evidence_blocked")
    return d, decision


def status(check):
    now = time.time()
    if check.get("consumed"):
        return "consumed"
    if now >= check["deadline"] or any(
        not 0 <= now - r["at"] < check["max_age"] for r in check["replies"].values()
    ):
        return "expired"
    if any(not r["ok"] or r["version"] != check["versions"][nid] for nid, r in check["replies"].items()):
        return "failed"
    return "ready" if set(check["replies"]) == set(check["versions"]) else "pending"


def consume(db, pid, nid, did, evidence_id, check_id):
    check = object_row(db, pid, "freshness", check_id)
    if (
        check["deployment_id"] != did
        or check["requester"] != nid
        or check["evidence_id"] != evidence_id
        or status(check) != "ready"
    ):
        fail(409, "freshness_not_ready")
    check["consumed"] = True
    update(db, check_id, check)
    Store.audit(db, pid, nid, "freshness.consumed", check_id, {"deployment_id": did})


def install(app, store, auth, node_identity):
    @app.post("/api/node/deployments/{did}/freshness")
    def start(did: str, who=Depends(auth)):
        pid, nid = node_identity(who)
        with store.tx() as db:
            d, decision = deployment(db, pid, nid, did)
            now = time.time()
            db.execute(
                "DELETE FROM objects WHERE project=? AND kind='freshness' AND created<?", (pid, now - 3600)
            )
            active = [c for c in objects(db, pid, "freshness") if status(c) in {"pending", "ready"}]
            if len(active) >= 32:
                fail(429, "too_many_freshness_checks")
            scope = object_row(db, pid, "scope", d["scope_id"])
            evidence = object_row(db, pid, "evidence", decision["evidence_id"])
            check = {
                "deployment_id": did,
                "requester": nid,
                "evidence_id": evidence["id"],
                "dataset_id": scope["dataset_id"],
                "measurement_id": scope["measurement_id"],
                "cohort_id": scope["cohort_id"],
                "versions": evidence["datasets"],
                "features": d["spec"]["features"],
                # Include data loading and transport in the age budget. A late
                # reply must never restart the scope's validity window.
                "deadline": now + (scope.get("freshness_max_age_seconds") or 5),
                "max_age": scope.get("freshness_max_age_seconds") or 5,
                "replies": {},
                "consumed": False,
            }
            cid = Store.put(db, pid, "freshness", check)
            Store.audit(db, pid, nid, "freshness.requested", cid, {"deployment_id": did})
        return {"id": cid, "status": "pending", "deadline": check["deadline"]}

    @app.get("/api/node/freshness")
    def pending(who=Depends(auth)):
        pid, nid = node_identity(who)
        with store.read() as db:
            if not object_row(db, pid, "node", nid)["enabled"]:
                fail(403, "node_disabled")
            return [
                {
                    "id": c["id"],
                    "dataset_id": c["dataset_id"],
                    "measurement_id": c["measurement_id"],
                    "cohort_id": c["cohort_id"],
                    "version": c["versions"][nid],
                    "features": c["features"],
                }
                for c in objects(db, pid, "freshness")
                if nid in c["versions"] and nid not in c["replies"] and status(c) == "pending"
            ]

    @app.post("/api/node/freshness/{cid}")
    def reply(cid: str, body: Reply, who=Depends(auth)):
        pid, nid = node_identity(who)
        with store.tx() as db:
            if not object_row(db, pid, "node", nid)["enabled"]:
                fail(403, "node_disabled")
            check = object_row(db, pid, "freshness", cid)
            if nid not in check["versions"]:
                fail(403, "not_a_participant")
            if nid in check["replies"]:
                old = check["replies"][nid]
                if any(old[k] != v for k, v in body.model_dump().items()):
                    fail(409, "divergent_freshness_reply")
                return {"status": status(check)}
            if status(check) != "pending":
                fail(409, "freshness_closed")
            check["replies"][nid] = {**body.model_dump(), "at": time.time()}
            update(db, cid, check)
        return {"status": status(check)}

    @app.get("/api/node/deployments/{did}/freshness/{cid}")
    def inspect(did: str, cid: str, who=Depends(auth)):
        pid, nid = node_identity(who)
        with store.read() as db:
            deployment(db, pid, nid, did)
            check = object_row(db, pid, "freshness", cid)
            if check["requester"] != nid or check["deployment_id"] != did:
                fail(403, "not_the_requester")
        now = time.time()
        nodes = []
        for participant in check["versions"]:
            reply = check["replies"].get(participant)
            state = "waiting"
            age = None
            if reply:
                age = max(0.0, now - reply["at"])
                state = (
                    "confirmed"
                    if reply["ok"] and reply["version"] == check["versions"][participant]
                    else "mismatch"
                )
                if now >= check["deadline"] or now < reply["at"] or age >= check["max_age"]:
                    state = "expired"
            nodes.append({"node_id": participant, "state": state, "reply_age_seconds": age})
        return {
            "id": cid,
            "status": status(check),
            "nodes": nodes,
            "max_age_seconds": check["max_age"],
            "deadline": check["deadline"],
            "responded": len(check["replies"]),
            "required": len(check["versions"]),
        }
