import hashlib
import os
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from cohortplane.contracts import canonical

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, name TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS tokens (id TEXT PRIMARY KEY, hash TEXT UNIQUE NOT NULL, project TEXT,
    role TEXT NOT NULL, name TEXT NOT NULL, node TEXT, revoked INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS objects (id TEXT PRIMARY KEY, project TEXT NOT NULL, kind TEXT NOT NULL,
    body TEXT NOT NULL, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS object_scope ON objects(project,kind);
CREATE INDEX IF NOT EXISTS evidence_latest ON objects(
    project, json_extract(body,'$.scope_id'), json_extract(body,'$.evaluated_at') DESC,
    COALESCE(json_extract(body,'$.created'),created) DESC, created DESC
) WHERE kind='evidence';
CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, project TEXT NOT NULL, run TEXT NOT NULL,
    node TEXT NOT NULL, round INTEGER NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0, lease TEXT, deadline REAL, result TEXT, error TEXT,
    UNIQUE(run,node,round));
CREATE INDEX IF NOT EXISTS job_claim ON jobs(node,status);
CREATE TABLE IF NOT EXISTS requests (project TEXT NOT NULL, key TEXT NOT NULL, hash TEXT NOT NULL,
    run TEXT NOT NULL, PRIMARY KEY(project,key));
CREATE TABLE IF NOT EXISTS audit (seq INTEGER PRIMARY KEY AUTOINCREMENT, project TEXT NOT NULL,
    at REAL NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL,
    detail TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL);
"""


def new_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:20]}"


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Store:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self.tx() as db:
            db.executescript(SCHEMA)
            db.execute("INSERT OR IGNORE INTO meta VALUES ('schema_version','1')")
            if db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0] != "1":
                raise ValueError("Unsupported database schema version")

    @contextmanager
    def tx(self):
        db = sqlite3.connect(self.path, timeout=15)
        os.chmod(self.path, 0o600)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @contextmanager
    def read(self):
        """A WAL snapshot that cannot write or reserve the single writer."""
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        try:
            yield db
        finally:
            db.rollback()
            db.close()

    @staticmethod
    def issue(db, project, role, name, node=None):
        token = "cp_" + secrets.token_urlsafe(32)
        tid = new_id("key")
        db.execute(
            "INSERT INTO tokens(id,hash,project,role,name,node) VALUES (?,?,?,?,?,?)",
            (tid, token_hash(token), project, role, name, node),
        )
        return {"id": tid, "token": token, "role": role, "name": name}

    @staticmethod
    def audit(db, project, actor, action, target, detail=None):
        last = db.execute("SELECT hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
        prev = last[0] if last else "0" * 64
        at = time.time()
        data = [project, at, actor, action, target, detail or {}, prev]
        checksum = hashlib.sha256(canonical(data).encode()).hexdigest()
        db.execute(
            "INSERT INTO audit(project,at,actor,action,target,detail,prev,hash) VALUES (?,?,?,?,?,?,?,?)",
            (project, at, actor, action, target, canonical(detail or {}), prev, checksum),
        )

    @staticmethod
    def put(db, project, kind, body, oid=None):
        oid = oid or new_id(kind)
        db.execute(
            "INSERT INTO objects VALUES (?,?,?,?,?)", (oid, project, kind, canonical(body), time.time())
        )
        return oid
