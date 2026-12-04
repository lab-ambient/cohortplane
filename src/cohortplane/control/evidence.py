"""Evidence lifecycle, deterministic planning and fail-closed applicability decisions."""

import json
import time

from cohortplane.contracts import RunInput, digest
from cohortplane.control.service import fail, object_row, objects, update
from cohortplane.control.store import Store


def revision(db, pid, actor, kind, body):
    value = body.model_dump()
    previous = value.get("supersedes")
    if previous:
        old = object_row(db, pid, kind, previous)
        if old.get("superseded_by") or old.get("revoked"):
            fail(409, "revision_not_current")
    value["definition_digest"] = digest(value)
    oid = Store.put(db, pid, kind, value)
    if previous:
        old["superseded_by"] = oid
        update(db, previous, old)
    Store.audit(db, pid, actor, kind + ".created", oid, {"supersedes": previous})
    return object_row(db, pid, kind, oid)


def dependencies(db, pid, scope, online=True):
    reasons = []
    for kind, key in [("measurement", "measurement_id"), ("cohort", "cohort_id")]:
        obj = object_row(db, pid, kind, scope[key])
        if obj.get("superseded_by"):
            reasons.append(kind + "_superseded")
        if obj.get("revoked"):
            reasons.append(kind + "_revoked")
    if scope.get("revoked"):
        reasons.append("scope_revoked")
    versions = {}
    for nid in scope["node_ids"]:
        node = object_row(db, pid, "node", nid)
        if not node["enabled"]:
            reasons.append("node_disabled:" + nid)
        if online and time.time() - node.get("seen", 0) > 120:
            reasons.append("node_offline:" + nid)
        ds = next((d for d in node.get("datasets", []) if d["id"] == scope["dataset_id"]), None)
        if not ds:
            reasons.append("dataset_missing:" + nid)
            continue
        if ds.get("measurement_id") != scope["measurement_id"]:
            reasons.append("measurement_mismatch:" + nid)
        if ds.get("cohort_id") != scope["cohort_id"]:
            reasons.append("cohort_mismatch:" + nid)
        versions[nid] = ds["version"]
    return sorted(set(reasons)), versions


def add_scope(db, pid, actor, body):
    value = body.model_dump()
    model = object_row(db, pid, "model", body.model_id)
    measurement = object_row(db, pid, "measurement", body.measurement_id)
    object_row(db, pid, "cohort", body.cohort_id)
    if model["spec"]["features"] != [x["name"] for x in measurement["fields"]]:
        fail(409, "measurement_feature_mismatch")
    for nid in body.node_ids:
        object_row(db, pid, "node", nid)
    value["model_digest"] = model["digest"]
    oid = Store.put(db, pid, "scope", value)
    Store.audit(db, pid, actor, "scope.created", oid)
    return object_row(db, pid, "scope", oid)


def validate_run(db, pid, spec):
    scope = object_row(db, pid, "scope", spec.scope_id)
    if (
        spec.operation != "evaluate"
        or scope["model_id"] != spec.model_id
        or set(scope["node_ids"]) != set(spec.node_ids)
        or scope["dataset_id"] != spec.dataset_id
    ):
        fail(409, "scope_run_mismatch")
    reasons, _ = dependencies(db, pid, scope)
    if reasons:
        fail(409, "scope_dependencies_invalid: " + ", ".join(reasons))
    return {key: scope[key] for key in ["measurement_id", "cohort_id", "model_digest"]}


def record_result(db, pid, rid, run):
    if not run.get("scope_id") or run["status"] != "succeeded" or run["operation"] != "evaluate":
        return
    if any(e["run_id"] == rid for e in objects(db, pid, "evidence")):
        return
    scope = object_row(db, pid, "scope", run["scope_id"])
    import json

    local = [json.loads(row["result"]) for row in db.execute("SELECT result FROM jobs WHERE run=?", (rid,))]
    checks = []
    # Rules apply to every selected node as well as the pooled result.
    for nid in run["node_ids"]:
        row = db.execute("SELECT result FROM jobs WHERE run=? AND node=?", (rid, nid)).fetchone()
        result = json.loads(row["result"])
        metrics = {
            "accuracy": (result["tp"] + result["tn"]) / result["n"],
            "brier": result["brier_sum"] / result["n"],
            "log_loss": result["loss_sum"] / result["n"],
        }
        checks.append(
            {
                "node_id": nid,
                "metric": "records",
                "value": result["n"],
                "passed": result["n"] >= scope["min_records_per_node"],
            }
        )
        for rule in scope["rules"]:
            v = metrics[rule["metric"]]
            passed = v >= rule["threshold"] if rule["operator"] == "gte" else v <= rule["threshold"]
            checks.append({"node_id": nid, **rule, "value": v, "passed": passed})
    for rule in scope["rules"]:
        v = run["summary"][rule["metric"]]
        checks.append(
            {
                "node_id": None,
                **rule,
                "value": v,
                "passed": v >= rule["threshold"] if rule["operator"] == "gte" else v <= rule["threshold"],
            }
        )
    value = {
        "scope_id": run["scope_id"],
        "run_id": rid,
        "model_id": run["model_id"],
        "datasets": run["datasets"],
        "context": run["evidence_context"],
        "summary": run["summary"],
        "checks": checks,
        "passed": all(c["passed"] for c in checks),
        "evaluated_at": run["completed_at"],
        "expires_at": run["completed_at"] + scope["valid_for_seconds"],
        "records": sum(x["n"] for x in local),
    }
    value["result_digest"] = digest(value)
    eid = Store.put(db, pid, "evidence", value)
    Store.audit(
        db,
        pid,
        "evidence-engine",
        "evidence.recorded",
        eid,
        {"scope_id": run["scope_id"], "passed": value["passed"]},
    )


def latest_evidence(db, pid, sid):
    """Read the latest record in the caller's snapshot, including revoked records."""
    row = db.execute(
        "SELECT * FROM objects WHERE project=? AND kind='evidence' "
        "AND json_extract(body,'$.scope_id')=? "
        "ORDER BY json_extract(body,'$.evaluated_at') DESC, "
        "COALESCE(json_extract(body,'$.created'),created) DESC, created DESC LIMIT 1",
        (pid, sid),
    ).fetchone()
    return {"id": row["id"], "created": row["created"], **json.loads(row["body"])} if row else None


def assess(db, pid, sid):
    scope = object_row(db, pid, "scope", sid)
    reasons, versions = dependencies(db, pid, scope)
    latest = latest_evidence(db, pid, sid)
    if not latest:
        reasons.append("evidence_missing")
    else:
        if latest.get("revoked"):
            reasons.append("evidence_revoked")
        if latest["expires_at"] <= time.time():
            reasons.append("evidence_expired")
        if latest["datasets"] != versions:
            reasons.append("dataset_changed")
        if not latest["passed"]:
            reasons.append("criteria_not_met")
    return {
        "scope_id": sid,
        "capability": scope["capability"],
        "status": "eligible" if not reasons else "blocked",
        "reasons": reasons,
        "evidence_id": latest["id"] if latest else None,
        "expires_at": latest["expires_at"] if latest else None,
        "next_action": "Use the governed deployment."
        if not reasons
        else "Resolve dependency issues, then run a scoped evaluation.",
        "meaning": "Configured research criteria only; not clinical certification.",
    }


def make_plan(db, pid, actor, body):
    candidates = []
    excluded = []
    for sid in body.scope_ids:
        scope = object_row(db, pid, "scope", sid)
        decision = assess(db, pid, sid)
        reasons, _ = dependencies(db, pid, scope)
        if decision["status"] == "eligible" or reasons:
            excluded.append(
                {
                    "scope_id": sid,
                    "reason": "already_eligible" if not reasons else "dependencies_invalid",
                    "details": reasons,
                }
            )
            continue
        cost = scope["cost_per_node"] * len(scope["node_ids"])
        candidates.append(
            {
                "scope_id": sid,
                "cost": cost,
                "priority": scope["priority"],
                "score": scope["priority"] / cost,
                "reasons": decision["reasons"],
            }
        )
    candidates.sort(key=lambda x: (-x["score"], -x["priority"], x["scope_id"]))
    selected = []
    remaining = body.budget
    for c in candidates:
        if c["cost"] <= remaining:
            selected.append(c)
            remaining -= c["cost"]
        else:
            excluded.append({**c, "reason": "budget_exceeded"})
    value = {
        **body.model_dump(),
        "selected": selected,
        "excluded": excluded,
        "estimated_cost": body.budget - remaining,
        "remaining_budget": remaining,
        "method": "priority_per_estimated_cost_v1",
        "status": "draft",
        "run_ids": [],
        "disclosure": "Operator estimates, not learned information gain or statistical certification.",
    }
    oid = Store.put(db, pid, "plan", value)
    Store.audit(db, pid, actor, "plan.created", oid)
    return object_row(db, pid, "plan", oid)


def execute_plan(db, pid, actor, plan_id):
    from cohortplane.control.service import create_run

    plan = object_row(db, pid, "plan", plan_id)
    if plan["status"] != "draft":
        return plan
    if not plan["selected"]:
        fail(409, "plan_has_no_tasks")
    runs = []
    for task in plan["selected"]:
        scope = object_row(db, pid, "scope", task["scope_id"])
        if assess(db, pid, scope["id"])["status"] == "eligible":
            fail(409, "plan_stale_replan")
        spec = RunInput(
            name="Validate " + scope["name"],
            operation="evaluate",
            scope_id=scope["id"],
            model_id=scope["model_id"],
            node_ids=scope["node_ids"],
            dataset_id=scope["dataset_id"],
            min_subjects=5,
        )
        runs.append(create_run(db, pid, actor, spec, "plan:" + plan_id + ":" + scope["id"]))
    plan.update(status="submitted", run_ids=runs)
    update(db, plan_id, plan)
    Store.audit(db, pid, actor, "plan.submitted", plan_id, {"run_ids": runs})
    return plan


def graph(db, pid):
    nodes = []
    edges = []
    for kind in ["measurement", "cohort", "model", "scope", "run", "evidence", "deployment", "plan"]:
        for obj in objects(db, pid, kind):
            if kind == "run" and not obj.get("scope_id"):
                continue
            nodes.append({"id": obj["id"], "kind": kind, "name": obj.get("name", obj["id"])})
            for key in ["measurement_id", "cohort_id", "model_id", "scope_id", "run_id", "supersedes"]:
                if obj.get(key):
                    edges.append({"from": obj[key], "to": obj["id"], "relation": key})
            for key in ["scope_ids", "run_ids"]:
                for target in obj.get(key, []):
                    edges.append({"from": target, "to": obj["id"], "relation": key})
    return {"nodes": nodes, "edges": edges}


def governance(db, pid):
    policies = objects(db, pid, "governance")
    return policies[0] if policies else {"require_evidence": False, "mode": "legacy_compatible"}
