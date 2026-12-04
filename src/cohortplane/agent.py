"""Optional local MCP bridge. All tools use the same scoped HTTP gateway."""

import argparse
from pathlib import Path
from typing import Literal

from cohortplane.contracts import RunInput
from cohortplane.sdk import Client


def build_server(client, writes=False):
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    server = FastMCP("Cohortplane")

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
    def list_resources(
        resource: Literal["nodes", "models", "runs", "deployments", "apps", "audit"],
    ) -> list[dict]:
        """List project-scoped infrastructure metadata; never return raw cohort records."""
        return client.list(resource)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
    def inspect_run(run_id: str) -> dict:
        """Inspect one run's aggregate results, lineage and node execution states."""
        return client.run(run_id)

    if writes:

        @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False))
        def submit_run(spec: RunInput, idempotency_key: str) -> dict:
            """Submit a run with operator credentials. Obtain user authorization before calling."""
            return client.submit(spec.model_dump(), idempotency_key)

        @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
        def cancel_run(run_id: str) -> dict:
            """Cancel a running experiment. Requires an operator credential and user authorization."""
            return client.cancel(run_id)

    return server


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8787")
    p.add_argument("--token-file", required=True)
    p.add_argument("--project", required=True)
    p.add_argument("--allow-writes", action="store_true")
    args = p.parse_args()
    client = Client(args.url, Path(args.token_file).read_text().strip(), args.project)
    try:
        build_server(client, args.allow_writes).run(transport="stdio")
    finally:
        client.close()


if __name__ == "__main__":
    main()
