"""Matched baseline/current HTTP load, with real auth, heartbeat writes and loopback sockets."""

import argparse
import asyncio
import hashlib
import json
import os
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from cohortplane.cli import initialize
from cohortplane.sdk import Client


def summarize(values):
    return {
        "p50_ms": statistics.median(values),
        "p95_ms": sorted(values)[int((len(values) - 1) * 0.95)],
        "samples_ms": values,
    }


async def load(url, owner, node, pid, concurrency):
    samples = {"read": [], "write": []}
    failures = []
    payload = {"datasets": [], "kernels": ["evaluate"]}
    async with httpx.AsyncClient(
        base_url=url, timeout=30, limits=httpx.Limits(max_connections=concurrency)
    ) as client:
        # Each closed-loop worker sends 25 sequential operations, 80% reads / 20% writes.
        async def worker():
            for i in range(25):
                write = i % 5 == 0
                start = time.perf_counter()
                response = await client.request(
                    "POST" if write else "GET",
                    "/api/node/heartbeat" if write else f"/api/projects/{pid}/nodes",
                    headers={"Authorization": "Bearer " + (node if write else owner)},
                    **({"json": payload} if write else {}),
                )
                samples["write" if write else "read"].append((time.perf_counter() - start) * 1000)
                if response.status_code != 200:
                    failures.append(response.status_code)

        start = time.perf_counter()
        await asyncio.gather(*(worker() for _ in range(concurrency)))
        elapsed = time.perf_counter() - start
    return {
        "clients": concurrency,
        "requests": concurrency * 25,
        "requests_per_second": concurrency * 25 / elapsed,
        "wall_seconds": elapsed,
        "failures": failures,
        **{k: summarize(v) for k, v in samples.items()},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--label", required=True)
    args = parser.parse_args()
    from cohortplane.control import store as store_module

    with tempfile.TemporaryDirectory(prefix="cohortplane-load-") as temporary:
        root = Path(temporary)
        initialize(root / "control.db", root / "owner.token")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        with (root / "server.log").open("w") as log:
            proc = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "cohortplane.cli",
                    "serve",
                    "--db",
                    str(root / "control.db"),
                    "--port",
                    str(port),
                ],
                stdout=log,
                stderr=log,
                env=os.environ.copy(),
            )
            try:
                for _ in range(200):
                    try:
                        if httpx.get(url + "/healthz", timeout=0.2).is_success:
                            break
                    except httpx.HTTPError:
                        pass
                    time.sleep(0.02)
                owner = (root / "owner.token").read_text()
                sdk = Client(url, owner)
                sdk.project = sdk.create_project("load")["id"]
                enrolled = sdk.enroll("load-node")
                # Warm auth, DB and HTTP paths before measured repetitions.
                asyncio.run(load(url, owner, enrolled["token"], sdk.project, 1))
                results = []
                for trial in range(3):
                    for clients in [1, 8, 32] if trial % 2 == 0 else [32, 8, 1]:
                        results.append(
                            {
                                "trial": trial,
                                **asyncio.run(load(url, owner, enrolled["token"], sdk.project, clients)),
                            }
                        )
                isolation = []
                store = store_module.Store(root / "control.db")
                for trial in range(9):
                    held = threading.Event()

                    def hold_writer():
                        with store.tx() as db:
                            db.execute("UPDATE meta SET value=value WHERE key='schema_version'")
                            held.set()
                            time.sleep(0.25)

                    with ThreadPoolExecutor() as pool:
                        future = pool.submit(hold_writer)
                        assert held.wait(timeout=2)
                        started = time.perf_counter()
                        sdk.list("nodes")
                        isolation.append((time.perf_counter() - started) * 1000)
                        future.result()
                sdk.close()
                assert not any(r["failures"] for r in results)
                Path(args.output).write_text(
                    json.dumps(
                        {
                            "label": args.label,
                            "store_sha256": hashlib.sha256(
                                Path(store_module.__file__).read_bytes()
                            ).hexdigest(),
                            "scope": "Loopback 80% reads / 20% heartbeat writes; one node; no TLS/WAN",
                            "read_during_250ms_writer": summarize(isolation),
                            "results": results,
                        },
                        indent=2,
                    )
                    + "\n"
                )
                print(args.label, [(r["clients"], round(r["requests_per_second"], 1)) for r in results])
            finally:
                proc.terminate()
                proc.wait(timeout=10)


if __name__ == "__main__":
    main()
