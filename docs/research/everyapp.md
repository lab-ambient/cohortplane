# EveryApp architecture study

Reviewed the upstream source and official documentation during implementation. This project is an independent implementation, not an EveryApp fork or an integration claiming SDK compatibility.

Sources:
- https://github.com/every-app/every-app/blob/main/README.md
- https://github.com/every-app/every-app/blob/main/packages/sdk/src/manifest.ts
- https://github.com/every-app/every-app/blob/main/packages/perimeter/src/index.ts
- https://github.com/every-app/every-app/blob/main/packages/perimeter/src/session.ts
- https://everyapp.com/docs/how-it-works
- https://everyapp.com/docs/agent/identity
- https://everyapp.com/docs/agent/manifest

Observed principles: gateway-owned identity; independent runtimes and storage; declarative capabilities; typed SDK and CLI; self-hosting; explicit public routes; default denial. The manifest is a typed leaf module, deployment validates it, and the perimeter owns the registry and enforcement. The session interface separates authentication from routing. App-scoped, short-lived signed identity prevents raw caller credentials from reaching an application.

Cohortplane adapts these boundaries: control plane owns projects, scoped identities and installed application capabilities; nodes own datasets and independent allowlists; a typed task contract is signed for a specific node and expiring lease. Nodes pull jobs without an inbound public port. Training weights and permitted aggregates are separate from raw records. Authentication is bearer-based with revocation, not a copy of EveryApp's OAuth/session machinery. SQLite is a single-controller deployment choice; remote runtimes communicate through HTTP, not Cloudflare service bindings. No dependency on EveryApp or Cloudflare is required.

Do not copy a web-app isolation claim onto numerical training. A bounded trusted kernel is not an arbitrary-code sandbox; dataset owners trust their installed node software and must review outbound aggregate/weight policies. Federation without differential privacy or secure aggregation does not provide either property.
