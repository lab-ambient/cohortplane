# API, SDK and agents

The live OpenAPI contract is `/api/openapi.json`; interactive reference is `/api/docs`. Public routes expose only static console assets, health and schema documentation. Data and management routes require bearer authentication. The console, CLI, SDKs and MCP bridge all use this boundary.

## Main routes

| Route | Access |
| --- | --- |
| `GET /api/me`, `GET /api/projects` | Authenticated human/project credential |
| `POST /api/projects` | Installation owner |
| `GET /api/projects/{id}/{nodes,models,runs,deployments,apps,audit}` | Project reader or higher |
| `POST /api/projects/{id}/{models,runs,deployments}` | Project operator or higher |
| `POST /api/projects/{id}/{nodes,tokens}` | Project admin or owner |
| `DELETE /api/projects/{id}/tokens/{id}` | Project admin or owner |
| `PUT /api/projects/{id}/nodes/{id}/{enable,disable}` | Project admin or owner |
| `PUT /api/projects/{id}/apps/{app}/{enable,disable}` | Project admin or owner |
| `POST /api/projects/{id}/runs/{id}/{cancel,retry}` | Project operator or higher |
| `DELETE /api/projects/{id}/deployments/{id}` | Project operator or higher |
| `POST /api/node/{heartbeat,claim}` | Enrolled node |
| `POST /api/node/jobs/{id}/{complete,fail,renew}` | Owning node and matching live lease |
| `GET /api/node/deployments/{id}` | Authorized active node |

Submit an `Idempotency-Key` for run creation. Reuse with identical content returns the same run; different content returns 409. IDs are scoped to a project; knowing another project's ID grants no access. Runs and models are durable and versioned. Audit reads accept `after=<sequence>` and return at most 500 events.

## Python

```python
from pathlib import Path
from cohortplane.sdk import Client

client = Client("https://control.example.org", Path("operator.token").read_text().strip(), "project_ID")
run = client.submit({
    "name": "Held-out evaluation",
    "operation": "evaluate",
    "model_id": "model_ID",
    "node_ids": ["node_A", "node_B"],
    "dataset_id": "health-cohort",
    "min_subjects": 20,
}, idempotency_key="study-v1-evaluation")
print(client.run(run["id"]))
client.close()
```

## TypeScript

`sdk/typescript` is a source-distributed typed SDK for a TypeScript-aware bundler/runtime. It is not published to npm and does not claim a compiled JavaScript distribution. `Cohortplane` supplies typed model/run inputs and generic response types. API validation remains authoritative.

## Optional MCP bridge

Install `uv sync --extra agent`. Configure an MCP client to launch:

```sh
uv run --extra agent python -m cohortplane.agent \
  --url https://control.example.org \
  --project project_ID --token-file /private/project-reader.token
```

The stdio bridge exposes `list_resources`, `inspect_run`, `inspect_evidence` and `check_capability`. It uses the official MCP Python SDK v1, pinned by the lockfile. `--allow-writes` additionally exposes `submit_run`, `cancel_run`, `plan_validation` and `execute_validation`; the gateway still requires operator permissions. Prefer a project reader credential unless writes are needed. Tool descriptions require caller authorization before mutations; this flag is capability exposure, not approval of any individual future action. No external credential is embedded in a tool description or result.

## Evidence infrastructure

[Evidence protocol and routes](evidence.md) covers definitions, scope decisions, budgeted plans, governance and per-request enforcement. Both SDKs expose these operations.
