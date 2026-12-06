import json
import secrets
import time

from fastapi import HTTPException

from cohortplane.contracts import APPS, ModelSpec, canonical, digest, parse_model
from cohortplane.control.store import Store, new_id
from cohortplane.identity import sign


def fail(status, code):
    raise HTTPException(status, code)


def object_row(db, project, kind, oid):
    row = db.execute(
        "SELECT * FROM objects WHERE id=? AND project=? AND kind=?", (oid, project, kind)
    ).fetchone()
    if not row:
        fail(404, "not_found")
    return {"id": row["id"], "created": row["created"], **json.loads(row["body"])}


def update(db, oid, body):
    db.execute("UPDATE objects SET body=? WHERE id=?", (canonical(body), oid))


def objects(db, project, kind):
    return [
        {"id": r["id"], "created": r["created"], **json.loads(r["body"])}
        for r in db.execute(
            "SELECT * FROM objects WHERE project=? AND kind=? ORDER BY created DESC", (project, kind)
        )
    ]


def enabled(db, project, operation):
    return any(
        operation in APPS[x["app"]]["operations"] and x["enabled"] for x in objects(db, project, "app")
    )


def register_model(db, project, name, spec, lineage=None):
    spec = parse_model(spec).model_dump()
    checksum = digest(spec)
    for m in objects(db, project, "model"):
        if m["digest"] == checksum:
            return m["id"]
    return Store.put(
        db, project, "model", {"name": name, "spec": spec, "digest": checksum, "lineage": lineage}
    )


def enqueue(db, project, rid, run, model):
    for node in run["node_ids"]:
        job = {
            "operation": run["operation"],
            "evidence_context": run.get("evidence_context"),
            "model": model,
            "model_digest": digest(model),
            "dataset_id": run["dataset_id"],
            "dataset_version": run["datasets"][node],
            "min_subjects": run["min_subjects"],
            "epochs": run["epochs"],
            "learning_rate": run["learning_rate"],
        }
        db.execute(
            "INSERT INTO jobs(id,project,run,node,round,body,status) VALUES (?,?,?,?,?,?,?)",
            (new_id("job"), project, rid, node, run["round"], canonical(job), "queued"),
        )


def create_run(db, project, actor, spec, key=None):
    raw = spec.model_dump()
    if key:
        if len(key) > 120:
            fail(422, "idempotency_key_too_long")
        old = db.execute("SELECT * FROM requests WHERE project=? AND key=?", (project, key)).fetchone()
        if old:
            if old["hash"] != digest(raw):
                fail(409, "idempotency_conflict")
            return old["run"]
    if not enabled(db, project, spec.operation):
        fail(403, "app_disabled")
    from cohortplane.control.evidence import validate_run

    evidence_context = validate_run(db, project, spec) if spec.scope_id else None
    model = object_row(db, project, "model", spec.model_id)
    if spec.operation == "train" and model["spec"]["kind"] != "logistic-v1":
        fail(409, "model_training_unsupported")
    versions = {}
    provenance = {}
    for nid in spec.node_ids:
        node = object_row(db, project, "node", nid)
        if not node["enabled"] or time.time() - node.get("seen", 0) > 120:
            fail(409, "node_unavailable")
        if spec.operation not in node.get("kernels", []):
            fail(409, "kernel_unavailable")
        datasets = {x["id"]: x for x in node.get("datasets", [])}
        data = datasets.get(spec.dataset_id)
        if not data or data["features"] != model["spec"]["features"]:
            fail(409, "dataset_schema_mismatch")
        versions[nid] = data["version"]
        provenance[nid] = {
            "text": data.get("provenance", "Provenance not supplied."),
            "synthetic": data.get("synthetic", False),
        }
    body = {
        **raw,
        "evidence_context": evidence_context,
        "datasets": versions,
        "dataset_provenance": provenance,
        "round": 1,
        "status": "running",
        "summary": None,
        "output_model_id": None,
    }
    rid = Store.put(db, project, "run", body)
    enqueue(db, project, rid, body, model["spec"])
    if key:
        db.execute("INSERT INTO requests VALUES (?,?,?,?)", (project, key, digest(raw), rid))
    Store.audit(
        db,
        project,
        actor,
        "run.created",
        rid,
        {"operation": spec.operation, "model_digest": model["digest"], "nodes": spec.node_ids},
    )
    return rid


def advance(db, project, rid):
    run = object_row(db, project, "run", rid)
    if run["status"] != "running":
        return
    jobs = list(db.execute("SELECT * FROM jobs WHERE run=? AND round=?", (rid, run["round"])))
    if any(x["status"] == "failed" for x in jobs):
        run["status"] = "failed"
        update(db, rid, run)
        Store.audit(db, project, "scheduler", "run.failed", rid)
        return
    if not all(x["status"] == "succeeded" for x in jobs):
        return
    results = [json.loads(x["result"]) for x in jobs]
    total = sum(x["n"] for x in results)
    if run["operation"] == "evaluate":
        sums = {k: sum(x[k] for x in results) for k in ["tp", "tn", "fp", "fn", "brier_sum", "loss_sum"]}
        run["summary"] = {
            **sums,
            "n": total,
            "accuracy": (sums["tp"] + sums["tn"]) / total,
            "brier": sums["brier_sum"] / total,
            "log_loss": sums["loss_sum"] / total,
            "scope": "pooled_record_weighted",
            "nodes": len(results),
        }
        run["status"] = "succeeded"
    else:
        old = json.loads(jobs[0]["body"])["model"]
        weights = [sum(x["weights"][i] * x["n"] for x in results) / total for i in range(len(old["weights"]))]
        intercept = sum(x["intercept"] * x["n"] for x in results) / total
        spec = ModelSpec(**{**old, "weights": weights, "intercept": intercept}).model_dump()
        run["summary"] = {
            "n": total,
            "rounds_completed": run["round"],
            "nodes": len(results),
            "method": "record_weighted_fedavg",
        }
        if run["round"] < run["rounds"]:
            run["round"] += 1
            enqueue(db, project, rid, run, spec)
        else:
            run["status"] = "succeeded"
            run["output_model_id"] = register_model(
                db, project, run["name"] + " / trained", spec, {"run_id": rid, "parent": run["model_id"]}
            )
    if run["status"] == "succeeded":
        run["completed_at"] = time.time()
    update(db, rid, run)
    from cohortplane.control.evidence import record_result

    record_result(db, project, rid, run)
    Store.audit(db, project, "scheduler", "run." + run["status"], rid, {"round": run["round"]})


def reap(db):
    expired = list(db.execute("SELECT * FROM jobs WHERE status='leased' AND deadline<?", (time.time(),)))
    for j in expired:
        state = "failed" if j["attempts"] >= 3 else "queued"
        db.execute("UPDATE jobs SET status=?,lease=NULL,error='lease_expired' WHERE id=?", (state, j["id"]))
        Store.audit(db, j["project"], "scheduler", "job.expired", j["id"], {"status": state})
        advance(db, j["project"], j["run"])


def claim(db, project, node_id, key):
    reap(db)
    node = object_row(db, project, "node", node_id)
    if not node["enabled"]:
        fail(403, "node_disabled")
    if db.execute("SELECT 1 FROM jobs WHERE node=? AND status='leased'", (node_id,)).fetchone():
        return None
    rows = db.execute(
        "SELECT * FROM jobs WHERE node=? AND project=? AND status='queued' ORDER BY rowid", (node_id, project)
    ).fetchall()
    for row in rows:
        run = object_row(db, project, "run", row["run"])
        if run["status"] != "running":
            continue
        if not enabled(db, project, run["operation"]):
            continue
        lease = secrets.token_urlsafe(24)
        deadline = time.time() + 120
        db.execute(
            "UPDATE jobs SET status='leased',lease=?,deadline=?,attempts=attempts+1 WHERE id=?",
            (lease, deadline, row["id"]),
        )
        payload = {
            "version": 1,
            "job_id": row["id"],
            "run_id": row["run"],
            "project": project,
            "node_id": node_id,
            "lease_id": lease,
            "expires_at": deadline,
            "round": row["round"],
            **json.loads(row["body"]),
        }
        Store.audit(db, project, node_id, "job.claimed", row["id"], {"round": row["round"]})
        return sign(key, payload)
    return None


def owned_job(db, project, node_id, jid, lease):
    j = db.execute(
        "SELECT * FROM jobs WHERE id=? AND project=? AND node=?", (jid, project, node_id)
    ).fetchone()
    if not j:
        fail(404, "not_found")
    if j["lease"] != lease:
        fail(409, "lease_mismatch")
    if not object_row(db, project, "node", node_id)["enabled"]:
        fail(403, "node_disabled")
    run = object_row(db, project, "run", j["run"])
    if j["status"] != "succeeded" and (
        j["status"] != "leased" or j["deadline"] < time.time() or run["status"] != "running"
    ):
        fail(409, "lease_inactive")
    return j


def complete(db, project, node, jid, payload):
    j = owned_job(db, project, node, jid, payload.lease_id)
    value = payload.result.model_dump()
    if j["status"] == "succeeded":
        if canonical(value) != j["result"]:
            fail(409, "result_conflict")
        return
    task = json.loads(j["body"])
    if not enabled(db, project, task["operation"]):
        fail(403, "app_disabled")
    if value["dataset_version"] != task["dataset_version"]:
        fail(422, "dataset_version_mismatch")
    if value["subjects"] < task["min_subjects"] or value["subjects"] > value["n"]:
        fail(422, "cohort_policy_failed")
    if task["operation"] == "evaluate":
        if sum(value[k] for k in ["tp", "tn", "fp", "fn"]) != value["n"]:
            fail(422, "invalid_confusion_matrix")
        if value["weights"] is not None or value["intercept"] is not None:
            fail(422, "unexpected_model_export")
        if value["brier_sum"] > value["n"] or value["loss_sum"] > 30 * value["n"]:
            fail(422, "invalid_loss")
    elif (
        value["weights"] is None
        or value["intercept"] is None
        or len(value["weights"]) != len(task["model"]["weights"])
    ):
        fail(422, "invalid_update_shape")
    db.execute("UPDATE jobs SET status='succeeded',result=?,error=NULL WHERE id=?", (canonical(value), jid))
    Store.audit(db, project, node, "job.completed", jid, {"result_digest": digest(value)})
    advance(db, project, j["run"])
