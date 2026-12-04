"""Start/stop only processes belonging to one generated local demo directory."""

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def stop(root):
    file = root / "pids.json"
    if not file.exists():
        return
    for pid in json.loads(file.read_text()):
        command = subprocess.run(["ps", "-p", str(pid), "-o", "args="], capture_output=True, text=True).stdout
        if "cohortplane.cli" in command and str(root) in command:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    time.sleep(0.5)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["start", "stop", "restart"])
    p.add_argument("--directory", default=".state/demo")
    p.add_argument("--port", type=int, default=8787)
    p.add_argument("--inference-port", type=int, default=8790)
    args = p.parse_args()
    root = Path(args.directory).resolve()
    if not (root / "report.json").exists():
        raise ValueError("Expected an existing demo directory with a report")
    if args.action in {"stop", "restart"}:
        stop(root)
    if args.action == "stop":
        print("Stopped matching demo processes; all persisted data retained.")
        return
    log = (root / "processes.log").open("a")
    children = []

    def launch(*command):
        process = subprocess.Popen(
            [sys.executable, "-m", "cohortplane.cli", *command],
            stdout=log,
            stderr=log,
            start_new_session=True,
        )
        children.append(process.pid)
        (root / "pids.json").write_text(json.dumps(children))

    launch("serve", "--db", str(root / "control.db"), "--port", str(args.port))
    for i in (1, 2):
        file = root / f"node-{i}.json"
        config = json.loads(file.read_text())
        if not config.get("development"):
            raise ValueError("This helper is for local demo configurations only")
        config["gateway"] = f"http://127.0.0.1:{args.port}"
        file.write_text(json.dumps(config, indent=2))
        launch("node", "--config", str(file))
    launch(
        "inference",
        "--config",
        str(root / "node-1.json"),
        "--token-file",
        str(root / "inference.token"),
        "--port",
        str(args.inference_port),
    )
    log.close()
    print(
        json.dumps({"console": f"http://127.0.0.1:{args.port}", "credential_file": str(root / "owner.token")})
    )


if __name__ == "__main__":
    main()
