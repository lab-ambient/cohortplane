import asyncio

import pytest

pytest.importorskip("mcp")
from cohortplane.agent import build_server


class Stub:
    def list(self, kind):
        return [{"id": "node-test", "kind": kind}]

    def run(self, rid):
        return {"id": rid, "status": "succeeded"}


def test_mcp_tools_and_default_readonly():
    async def check():
        server = build_server(Stub())
        names = {t.name for t in await server.list_tools()}
        assert names == {"list_resources", "inspect_run", "inspect_evidence", "check_capability"}
        result = await server.call_tool("inspect_run", {"run_id": "run-test"})
        assert "succeeded" in str(result)
        writable = build_server(Stub(), writes=True)
        assert {t.name for t in await writable.list_tools()} == names | {
            "submit_run",
            "cancel_run",
            "plan_validation",
            "execute_validation",
        }

    asyncio.run(check())
