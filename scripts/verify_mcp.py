"""Read-only MCP stdio acceptance against a local disposable research network."""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from cohortplane.cli import write_secret
from cohortplane.sdk import Client


async def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", default=".state/demo")
    parser.add_argument("--url", default="http://127.0.0.1:8787")
    args = parser.parse_args()
    root = Path(args.directory)
    report = json.loads((root / "report.json").read_text())
    client = Client(args.url, (root / "owner.token").read_text(), report["project"]["id"])
    credential = client.request(
        "POST", client.resource("tokens"), json={"name": "MCP acceptance", "role": "reader"}
    )
    path = root / (credential["id"] + ".token")
    write_secret(path, credential["token"])
    try:
        params = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "cohortplane.agent",
                "--url",
                args.url,
                "--project",
                client.project,
                "--token-file",
                str(path.resolve()),
            ],
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listing = await session.list_tools()
                assert {t.name for t in listing.tools} == {
                    "list_resources",
                    "inspect_run",
                    "inspect_evidence",
                    "check_capability",
                }
                result = await session.call_tool("list_resources", {"resource": "nodes"})
                assert not result.isError
                result = await session.call_tool("inspect_run", {"run_id": report["training_run"]})
                assert not result.isError
                result = await session.call_tool("inspect_evidence", {})
                assert not result.isError
                workspace = client.evidence_workspace()
                if workspace["scope"]:
                    result = await session.call_tool(
                        "check_capability", {"scope_id": workspace["scope"][0]["id"]}
                    )
                    assert not result.isError
                client.request("DELETE", client.resource("tokens/" + credential["id"]))
                denied = await session.call_tool("list_resources", {"resource": "nodes"})
                assert denied.isError
        print(
            "MCP PASS: stdio negotiation, read-only catalog, node/run/evidence tools, credential revocation."
        )
    finally:
        client.request("DELETE", client.resource("tokens/" + credential["id"]))
        client.close()
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    asyncio.run(main())
