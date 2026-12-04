# Console design record

Cohortplane’s implemented console follows the Lab Ambient visual family while using its own connected-plane mark. [DESIGN.md](../DESIGN.md) owns extracted visual tokens and reusable guidance; [.impeccable/design.json](../.impeccable/design.json) extends them with preview components and responsive metadata. Synthesized tonal ramps in the sidecar are preview metadata, not extra CSS colors. [PRODUCT.md](../PRODUCT.md) and the [console brief](../.impeccable/briefs/console.md) remain the product and surface authorities.

## Implemented surface

The authenticated shell exposes Overview, Runs, Nodes, Models, Deployments, Applications, Access and Audit trail. The overview presents API-backed availability and recent work. Run inspection presents aggregate results, per-node execution, immutable model lineage and recorded dataset provenance. Applications are enforced built-in capability modules, not a shipped third-party plugin marketplace. The implementation uses ordinary HTML, CSS and JavaScript with a locally loaded Manrope font.

The desktop sidebar is sticky; at 680px and below it becomes a static top navigation with wrapping destinations. Forms, network layout and application rows stack. Tables retain their columns and scroll inside their own wrappers. This preserves comparisons without introducing horizontal page scrolling. Focus outlines, a skip link, labeled fields, table headers, current-page semantics and reduced-motion handling are present; this record does not claim a comprehensive accessibility audit.

## Error recovery and provenance

The final scoped review identified two issues: unavailable-node recovery needed durable guidance, and run results needed visible dataset provenance. Both were resolved before the reviewer’s scoped ship disposition.

A failed form submission retains entered values and adds a persistent focused alert. An unavailable selected node yields guidance to reconnect or choose another node, refresh node status and retry. Refresh node status updates available choices within the existing form. Toast feedback remains supplementary. Run details show provenance pinned to the run; historical runs without provenance explicitly request source verification. Failed runs expose retry for users with write permission.

The main result captures use the reproducible UCI Breast Cancer Wisconsin (Diagnostic) experiment, not patient or wearable production data. It uses two simulated sites from one public dataset and bounded logistic training. Read [public-data provenance and limitations](research/public-data.md) before interpreting the metrics. The screenshots demonstrate infrastructure and console behavior, not clinical performance, external-site generalization, secure aggregation, differential privacy or regulatory compliance.

## Visual evidence

Full-page captures were inspected by the coordinating agent. The documenter checked their presence and traced design facts against `style.css`, `index.html`, `app.js` and `mark.svg`.

| Surface | Desktop | Mobile |
| --- | --- | --- |
| Sign-in | [1440px](screenshots/login-1440.png) | — |
| Overview | [1440px](screenshots/overview-1440.png) | [390px](screenshots/overview-390.png) |
| Run inspection | [1440px](screenshots/run-1440.png) | [390px](screenshots/run-390.png) |
| Nodes | [1440px](screenshots/nodes-1440.png) | — |
| Applications | [1440px](screenshots/apps-1440.png) | — |
| Audit trail | [1440px](screenshots/audit-1440.png) | — |
| Run form | — | [390px](screenshots/run-form-390.png) |

## Verification scope

The coordinating agent reports 15 passing Python tests, strict TypeScript checking, all eight browser routes at 320/390/1440px, a real HTTP experiment with two independent nodes and six UCI training rounds, and a Compose experiment with two nodes, three training rounds and authenticated inference. These checks were not rerun by the documenter. The coordinating agent also verified MCP stdio negotiation, tool calls and immediate credential revocation against the running gateway. Consult [verification](verification.md) for commands and [status](status.md) for remaining production gates. No cloud deployment or clinical readiness is claimed.
