import sqlite3

from cohortplane.control.evidence import latest_evidence
from cohortplane.control.service import object_row, update
from cohortplane.control.store import Store


def test_existing_database_index_and_snapshot_invalidation(tmp_path):
    path = tmp_path / "db"
    store = Store(path)
    with store.tx() as db:
        db.execute("DROP INDEX evidence_latest")
        old = Store.put(db, "p", "evidence", {"scope_id": "s", "evaluated_at": 10})
        newest = Store.put(db, "p", "evidence", {"scope_id": "s", "evaluated_at": 20})
        Store.put(db, "other-project", "evidence", {"scope_id": "s", "evaluated_at": 99})
        Store.put(db, "p", "evidence", {"scope_id": "other-scope", "evaluated_at": 99})
    store = Store(path)  # Backfill index on an existing database.
    with store.read() as snapshot:
        assert latest_evidence(snapshot, "p", "s")["id"] == newest
        with store.tx() as writer:
            value = object_row(writer, "p", "evidence", newest)
            value["revoked"] = True
            update(writer, newest, value)
        assert not latest_evidence(snapshot, "p", "s").get("revoked")
    with store.read() as db:
        assert latest_evidence(db, "p", "s")["revoked"]
        assert latest_evidence(db, "p", "missing") is None
        assert db.execute("SELECT name FROM sqlite_master WHERE name='evidence_latest'").fetchone()
    with store.tx() as db:
        value = object_row(db, "p", "evidence", old)
        value["evaluated_at"] = 30
        update(db, old, value)
    with store.read() as db:
        assert latest_evidence(db, "p", "s")["id"] == old
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
