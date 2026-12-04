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

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
    def inspect_evidence() -> dict:
        """Inspect definitions, evidence, validation plans and current capability decisions."""
        return client.evidence_workspace()

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
    def check_capability(scope_id: str) -> dict:
        """Check configured research eligibility; never interpret this as clinical certification."""
        return client.capability_decision(scope_id)

    if writes:

        @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False))
        def plan_validation(name: str, scope_ids: list[str], budget: int) -> dict:
            """Create a budgeted draft. Does not launch jobs. Requires user authorization."""
            return client.plan_validation(name, scope_ids, budget)

        @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False))
        def execute_validation(plan_id: str) -> dict:
            """Launch a reviewed validation plan. Requires operator access and user authorization."""
            return client.execute_plan(plan_id)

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
