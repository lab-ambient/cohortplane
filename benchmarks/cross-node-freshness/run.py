"""Same trained forests; cross-node faults with unchanged heartbeat metadata."""

import hashlib
import importlib.util
import json
import platform
import time
from pathlib import Path
from unittest.mock import patch

from cohortplane.evidence_contracts import ScopeInput

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("forest", HERE.parent / "onnx-evaluation/run.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def probe(ctx):
    call, prefix, nodes = ctx["call"], ctx["prefix"], ctx["nodes"]
    scope = {k: v for k, v in ctx["scope"].items() if k in ScopeInput.model_fields}
    scope.update(name="Cross-node confirmation", freshness_max_age_seconds=5)
    scope = call("POST", prefix + "/scopes", scope)
    run = call(
        "POST",
        prefix + "/runs",
        dict(
            name="Freshness evaluation",
            operation="evaluate",
            model_id=ctx["m"]["id"],
            node_ids=[n.config["node_id"] for n in nodes],
            dataset_id="records",
            scope_id=scope["id"],
            min_subjects=5,
        ),
    )
    for _ in range(10):
        for n in nodes:
            n.once()
        run = call("GET", prefix + "/runs/" + run["id"])
        if run["status"] != "running":
            break
    assert run["status"] == "succeeded"
    deployed = call(
        "POST",
        prefix + "/deployments",
        {**ctx["deployment_body"], "name": "freshness", "scope_id": scope["id"]},
    )
    did = deployed["id"]
    infer = ctx["infer"]
    headers = ctx["headers"]
    payload = ctx["payload"]
    paths = [Path(next(iter(n.datasets.values()))["path"]) for n in nodes]
    snapshots = [p.read_bytes() for p in paths]
    rows = []
    for fault in (
        "unchanged",
        "remote_change",
        "remote_missing",
        "remote_no_response",
        "expired",
        "after_confirmation_change",
    ):
        start = time.perf_counter()
        check = infer.post("/freshness/" + did, headers=headers).json()["id"]
        if fault == "remote_change":
            paths[1].write_bytes(snapshots[1] + b"\n")
        if fault == "remote_missing":
            paths[1].unlink()
        # Independent on-demand policy baseline: same snapshots, unavailable
        # participant => deny. This does not pretend to be an OPA performance run.
        matches = []
        for i, p in enumerate(paths):
            try:
                matches.append(
                    hashlib.sha256(p.read_bytes()).digest() == hashlib.sha256(snapshots[i]).digest()
                )
            except OSError:
                matches.append(False)
        control = all(matches) and fault not in {"remote_no_response", "expired"}
        for i, n in enumerate(nodes):
            if not (fault == "remote_no_response" and i == 1):
                n.confirm_freshness()
        if fault == "after_confirmation_change":
            paths[1].write_bytes(snapshots[1] + b"\n")

        def send():
            return infer.post(
                "/predict/" + did, headers=headers, json={**payload, "freshness_id": check}
            ).status_code

        if fault == "expired":
            with patch("time.time", return_value=time.time() + 6):
                code = send()
        else:
            code = send()
        replay = send() if code == 200 else None
        legacy = infer.post(ctx["route"], headers=headers, json=payload).status_code
        rows.append(
            {
                "fault": fault,
                "matched_predicate_allow": control,
                "confirmation_http": code,
                "heartbeat_only_http": legacy,
                "replay_http": replay,
                "seconds": time.perf_counter() - start,
            }
        )
        assert (code == 200) == control
        for p, raw in zip(paths, snapshots, strict=True):
            p.write_bytes(raw)
    return rows


result = {"protocol_sha256": study.sha(HERE / "protocol.json"), "platform": platform.platform(), "runs": []}
for dataset in ("wdbc", "banknote"):
    for seed in (7, 19, 43):
        entry = study.run(dataset, seed, study.ROOT / ".state/onnx-public-data", freshness_probe=probe)
        result["runs"].append(entry)
        print(dataset, seed, entry["cross_node_freshness"], flush=True)
(HERE / "results.json").write_text(json.dumps(result, indent=2) + "\n")
