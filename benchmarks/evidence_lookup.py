"""Local before/after study, not a competing-product benchmark; never publishes website data."""

import hashlib
import json
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_evidence import decision, evaluate, governed  # noqa: E402
from test_platform import system  # noqa: E402

from cohortplane.control import evidence  # noqa: E402
from cohortplane.control.service import objects  # noqa: E402
from cohortplane.control.store import Store  # noqa: E402


def scan(db, pid, sid):
    entries = [e for e in objects(db, pid, "evidence") if e["scope_id"] == sid]
    return max(entries, key=lambda e: (e["evaluated_at"], e["created"])) if entries else None


def summary(values):
    return {"median_ms": statistics.median(values), "p95_ms": sorted(values)[int(0.95 * (len(values) - 1))]}


def write_cost(folder):
    results = {"scan": [], "indexed": []}
    for trial in range(3):
        for name in ["scan", "indexed"] if trial % 2 else ["indexed", "scan"]:
            path = Path(folder) / f"write-{trial}-{name}"
            store = Store(path)
            if name == "scan":
                with store.tx() as db:
                    db.execute("DROP INDEX evidence_latest")
            start = time.perf_counter()
            with store.tx() as db:
                for i in range(10000):
                    Store.put(
                        db,
                        "p",
                        "evidence",
                        {
                            "scope_id": str(i % 100),
                            "evaluated_at": i,
                            "checks": [{"metric": "accuracy", "value": 0.9}] * 10,
                        },
                        oid=f"e-{i}",
                    )
            elapsed = (time.perf_counter() - start) * 1000
            results[name].append({"batch_ms": elapsed, "database_bytes": path.stat().st_size})
    return {
        "records_per_transaction": 10000,
        "trials": results,
        "scope": "Synthetic batch insert including commit; not single-write or audit throughput",
    }


def main():
    reports = []
    original = evidence.latest_evidence
    with tempfile.TemporaryDirectory(prefix="cp-lookup-") as folder:
        for count in [100, 1000, 10000]:
            root = Path(folder) / str(count)
            root.mkdir()
            fixture = system.__wrapped__(root)
            g = governed.__wrapped__(fixture)
            evaluate(g)
            client, headers, prefix, _, _, app, _ = fixture
            pid = prefix.rsplit("/", 1)[1]
            sid = g[4]["id"]
            with app.state.store.tx() as db:
                source = original(db, pid, sid)
                # Both relevant history and unrelated scopes; no fake latest-result shortcut.
                for i in range(count - 1):
                    body = {k: v for k, v in source.items() if k not in {"id", "created"}}
                    body.update(
                        scope_id=sid if i % 2 else "other-scope", evaluated_at=source["evaluated_at"] - i - 1
                    )
                    Store.put(db, pid, "evidence", body)
            expected = decision(g)
            timings = {name: [] for name in ["scan", "indexed"]}
            # Interleaved order counters systematic warm-up/drift; same DB, auth, route, records.
            for trial in range(35):
                order = [("scan", scan), ("indexed", original)]
                if trial % 2:
                    order.reverse()
                for name, implementation in order:
                    with patch.object(evidence, "latest_evidence", implementation):
                        start = time.perf_counter()
                        response = client.get(prefix + "/scopes/" + sid + "/decision", headers=headers)
                        elapsed = (time.perf_counter() - start) * 1000
                    assert response.status_code == 200 and response.json() == expected
                    if trial >= 5:
                        timings[name].append(elapsed)
            with app.state.store.read() as db:
                plan = [
                    tuple(row)
                    for row in db.execute(
                        "EXPLAIN QUERY PLAN SELECT * FROM objects WHERE project=? AND kind='evidence' "
                        "AND json_extract(body,'$.scope_id')=? "
                        "ORDER BY json_extract(body,'$.evaluated_at') DESC, "
                        "COALESCE(json_extract(body,'$.created'),created) DESC, created DESC LIMIT 1",
                        (pid, sid),
                    )
                ]
            reports.append(
                {
                    "history_records": count,
                    "samples_per_method": 30,
                    "timings": {name: summary(v) for name, v in timings.items()},
                    "raw_ms": timings,
                    "query_plan": plan,
                }
            )
            client.close()
        writes = write_cost(folder)
    report = {
        "scope": (
            "Authenticated in-process TestClient decision route; "
            "local before/after, not WAN or competitor latency"
        ),
        "data": "Lab Ambient synthetic fixture records; 2 sites, half unrelated scopes",
        "platform": platform.platform(),
        "cases": reports,
        "write_cost": writes,
        "sources": {
            str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [
                Path(__file__),
                ROOT / "src/cohortplane/control/evidence.py",
                ROOT / "src/cohortplane/control/store.py",
            ]
        },
    }
    output = ROOT / ".state/evidence-lookup.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n")
    for row in reports:
        print(row["history_records"], row["timings"], flush=True)
    print(output)


if __name__ == "__main__":
    main()
