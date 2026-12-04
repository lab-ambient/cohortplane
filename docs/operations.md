# Deployment and operations

## Local Compose

`docker compose up --build -d` creates an isolated control volume and two independent node volumes. The bootstrap creates one local synthetic project and node credentials; it is idempotent after successful setup. Runtime services are non-root, drop Linux capabilities and do not receive the Docker socket. The one-shot bootstrap is root only to initialize and assign new volume ownership.

Console: `http://127.0.0.1:8788`. Inference: `http://127.0.0.1:8791`. These are local development bindings, not internet deployment. Read the owner credential locally with `docker compose exec control cat /state/owner.token`. Do not paste credentials into issues or source files. Read the inference credential from `/node/inference.token` in the inference container only when configuring a trusted client.

`uv run python scripts/verify_compose.py` runs real multi-container training, evaluation and inference without printing credentials. `docker compose down` stops services and retains data. `docker compose down -v` removes data and is destructive; use only for disposable fixtures.

## Independent hosts

Install the wheel on the controller and each node. Initialize the controller with `cohortplane init`, run `cohortplane serve` behind your TLS reverse proxy, enroll nodes, and distribute their private configurations. Nodes poll the controller over HTTPS; no incoming computation endpoint is required. Run each process under your service manager with a restart policy. The optional inference server binds loopback by default; exposing it requires a separate authenticated TLS perimeter.

The controller supports one instance and a local SQLite WAL filesystem. Do not share its database over NFS or start uncoordinated controller replicas. Keep clocks synchronized: lease expiry uses wall time. Keep credentials and the signing key database in encrypted storage. Reverse proxies must enforce body limits, host restrictions and appropriate rate limits before external exposure. Forwarded-header trust must be explicitly configured for the chosen proxy.

## Backups and recovery

Use `cohortplane backup --db /private/control.db --output /private/backups/control.sqlite`. It uses SQLite's online backup API and refuses an existing target. The backup includes credential hashes, audit and the signing private key. Protect it as a secret. Separately back up node datasets/configurations and journals; the controller cannot restore missing local records.

Stop the controller, retain the current database and its WAL files as a recovery copy, restore the consistent backup into a new path, and start with that path. Test recovery in isolation before changing the live path. Pending leases expire and are requeued on the next claim/run read. Credentials issued after the snapshot are absent after restoration and must be reissued. Do not restore a controller backup over a different active network without reviewing enrollment and identity.

## Cancellation, failures and updates

Cancellation invalidates future result acceptance but does not remotely kill a bounded kernel already running. A failed node can be restarted with its existing configuration. Dataset edits after submission cause `dataset_changed`; review and submit a new run rather than accepting an unpinned result. Policy failures need local policy/data review; the controller cannot override them.

Back up before upgrading. The current schema version is 1; unknown versions fail startup. There is no general migration/rollback framework yet. Keep node/control versions aligned. Rotating the controller signing key requires operator redistribution of its pinned public key; automatic key rotation is not implemented.

The multi-process `scripts/demo.py` writes process IDs under its state directory and prints report paths. It launches persistent local processes. Use `uv run python scripts/local_processes.py stop --directory .state/demo` to stop matching demo processes while retaining state, or replace `stop` with `restart` to reopen the existing network. The helper checks process command lines before stopping them; it is a local convenience, not a production service supervisor.
