import argparse
import json
import os
import sqlite3
from pathlib import Path

import uvicorn

from cohortplane.control.store import Store


def write_secret(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as out:
        out.write(json.dumps(data, indent=2) if isinstance(data, dict) else data)


def initialize(db_path, token_file):
    if Path(token_file).exists():
        raise ValueError("Token output already exists; refusing to overwrite")
    store = Store(db_path)
    with store.tx() as db:
        if db.execute("SELECT 1 FROM tokens WHERE role='owner'").fetchone():
            raise ValueError("Already initialized; use the existing credential")
        issued = Store.issue(db, None, "owner", "Self-host owner")
        write_secret(token_file, issued["token"])
        Store.audit(db, "system", "bootstrap", "owner.created", issued["id"])
    return {"database": str(db_path), "credential_file": str(token_file)}


def main():
    parser = argparse.ArgumentParser(prog="cohortplane")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="Initialize a new control plane and write a private owner credential")
    init.add_argument("--db", default=".state/control.db")
    init.add_argument("--token-file", default=".state/owner.token")
    serve = sub.add_parser("serve", help="Run the gateway and console")
    serve.add_argument("--db", default=".state/control.db")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8787)
    node = sub.add_parser("node", help="Run an outbound polling node")
    node.add_argument("--config", required=True)
    node.add_argument("--once", action="store_true")
    infer = sub.add_parser("inference", help="Run authenticated node-local inference")
    infer.add_argument("--config", required=True)
    infer.add_argument("--token-file", required=True)
    infer.add_argument("--host", default="127.0.0.1")
    infer.add_argument("--port", type=int, default=8790)
    api = sub.add_parser("request", help="Call any API using a credential file; output structured JSON")
    api.add_argument("method", choices=["GET", "POST", "PUT", "DELETE"])
    api.add_argument("path")
    api.add_argument("--url", default="http://127.0.0.1:8787")
    api.add_argument("--token-file", default=".state/owner.token")
    api.add_argument("--body", help="Path to JSON request body")
    backup = sub.add_parser("backup", help="Create a transaction-consistent SQLite backup")
    backup.add_argument("--db", default=".state/control.db")
    backup.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.command == "init":
        print(json.dumps(initialize(args.db, args.token_file)))
    elif args.command == "serve":
        from cohortplane.control.api import create_app

        uvicorn.run(create_app(args.db), host=args.host, port=args.port, access_log=False)
    elif args.command in {"node", "inference"}:
        from cohortplane.node.runtime import Node, read_config

        runtime = Node(read_config(args.config))
        if args.command == "inference":
            from cohortplane.node.serving import create_serving_app

            app = create_serving_app(runtime, Path(args.token_file).read_text().strip())
            uvicorn.run(app, host=args.host, port=args.port, access_log=False)
        elif args.once:
            print(json.dumps({"worked": runtime.once()}))
        else:
            runtime.run()
    elif args.command == "request":
        from cohortplane.sdk import Client

        client = Client(args.url, Path(args.token_file).read_text().strip())
        kwargs = {"json": json.loads(Path(args.body).read_text())} if args.body else {}
        try:
            print(json.dumps(client.request(args.method, args.path, **kwargs), indent=2))
        finally:
            client.close()
    elif args.command == "backup":
        if Path(args.output).exists():
            raise ValueError("Backup target already exists")
        with sqlite3.connect(args.db) as source, sqlite3.connect(args.output) as target:
            source.backup(target)
        os.chmod(args.output, 0o600)
        print(json.dumps({"backup": args.output}))


if __name__ == "__main__":
    main()
