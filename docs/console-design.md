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

## Aggregate visualization extension

`visuals.js`, wired through `app.js`, renders gateway aggregates without record-level data. This is an ordinary console extension: existing tokens, `DESIGN.md` and `.impeccable/design.json` remain unchanged. Slate and porcelain, Manrope, flat ruled sections and the existing responsive breakpoints remain compatible with the incumbent system; no system change or normative-token drift was identified in this scoped review.

- Overview topology shows reported availability, kernels and local data boundaries for up to eight nodes. Evaluation comparison groups by dataset ID, pinned dataset versions and node set. Its metric selector switches accuracy, Brier score and log loss, with direction of improvement stated; the latest eight completed evaluations link to run inspection.
- Runs show execution-state counts. Training inspection shows record-weighted coefficients for complete rounds, feature/intercept selection, round selection, exact values and linked node record contributions. Partial rounds are excluded; the default contribution context follows the latest complete round. This is not a loss or validation curve.
- Evaluation inspection shows pooled confusion counts and percentages, node contributions and node accuracy, with cohort-size/composition caveats. Model selection shows signed weights and intercept: coefficients depend on input scaling and are not feature importance.
- The node capability matrix uses text values for availability and reported kernels; local policy can still reject tasks. Serving paths connect models, deployments and authorized nodes, not inference-server health. Audit bars count actions in loaded events only, showing the eight largest counts rather than complete-history rates.

Labeled controls retain focus treatment, chart values remain visible, and the trajectory provides an exact-value table. Topology and serving paths stack on mobile; the trajectory scrolls within its own container. These are surface-specific layouts, not new system tokens.

The finish reviewer initially found one partial-round mismatch between trajectory and contributions. It was corrected and regression-tested; the finding was resolved with a scoped ship verdict. The detector was attempted once and returned permission denied, so there is no detector result.

### Visualization evidence

The documenter verified these files exist; the coordinating agent supplied browser and review results. Captures use the public-data demo and do not establish clinical performance.

| Surface | Desktop | Mobile |
| --- | --- | --- |
| Overview | [1440px](../.impeccable/review/visuals/overview-1440.png) | [390px](../.impeccable/review/visuals/overview-390.png) |
| Evaluation | [1440px](../.impeccable/review/visuals/evaluation-1440.png) | [390px](../.impeccable/review/visuals/evaluation-390.png) |
| Training | [1440px](../.impeccable/review/visuals/training-1440.png) | [390px](../.impeccable/review/visuals/training-390.png) |
| Nodes | [1440px](../.impeccable/review/visuals/nodes-1440.png) | [390px](../.impeccable/review/visuals/nodes-390.png) |
| Models | [1440px](../.impeccable/review/visuals/models-1440.png) | [390px](../.impeccable/review/visuals/models-390.png) |
| Deployments | [1440px](../.impeccable/review/visuals/deployments-1440.png) | [390px](../.impeccable/review/visuals/deployments-390.png) |
| Audit | [1440px](../.impeccable/review/visuals/audit-1440.png) | [390px](../.impeccable/review/visuals/audit-390.png) |

## Verification scope

The coordinating agent reports 15 passing Python tests, strict TypeScript checking, all eight browser routes at 320/390/1440px, a real HTTP experiment with two independent nodes and six UCI training rounds, and a Compose experiment with two nodes, three training rounds and authenticated inference. These checks were not rerun by the documenter. The coordinating agent also verified MCP stdio negotiation, tool calls and immediate credential revocation against the running gateway. Consult [verification](verification.md) for commands and [status](status.md) for remaining production gates. No cloud deployment or clinical readiness is claimed.

## Workflow and inspection extension

This ordinary extension preserves `DESIGN.md` and `.impeccable/design.json`. Existing Lab Ambient colors, Manrope, flat ruled surfaces and responsive conventions remain compatible; no normative tokens were added. All interface copy remains English. Authored outline icons use a 24px viewBox alongside visible labels, with decorative SVGs hidden from assistive technology.

The overview explains the product purpose and maps Connect data → Train together → Evaluate results → Deploy locally. Stage selection reveals local data boundaries, permitted outputs and workspace records. Role-aware actions open forms or exploration routes. Training/evaluation forms prefill operation and rounds; missing prerequisites lead to setup. Stage changes and form opening never start execution.

The node explorer exposes heartbeat, availability, reported kernels and expandable dataset provenance, features, synthetic/source status and pinned version. Capabilities do not override local policy; raw records are not browsable. Model ancestry connects baselines and trained versions with training runs, derived models and deployments. Model selection stays linked to signed-weight inspection, and unavailable earlier ancestry is labeled.

Execution shows pinned inputs, round sequence, jobs and output state, not wall-clock durations. Select rounds and jobs, filter issues and inspect recovery guidance. Completed training rounds synchronize timeline, coefficient chart and contributions; incomplete rounds do not create chart points. Explicit refresh retains the selected round. Rerendered controls regain focus. Automatic overview/run polling pauses while focus is inside the workflow or inspector, chart controls are active, or a form is open. State transitions respect reduced motion.

### Workflow evidence

The coordinating agent reports passing journey browser checks at 320/390/1440px, journey and visualization Node checks, all 15 Python tests and the full eight-route mutation regression on an isolated synthetic demo. An independent finish review returned a scoped ship disposition with no findings across source and twelve captures. The documenter traced behavior against `journey.js`, `icons.js`, `app.js`, `style.css` and test sources and confirmed the capture inventory; these checks were not rerun by the documenter.

The twelve captures at `.impeccable/review/journey/{login,overview,nodes,lineage,execution,deployments}-{1440,390}.png` are local ignored review artifacts, not shipped documentation assets. The detector launcher completed once through `sh` with output `[]`; this is a limited result, not a comprehensive audit. Local HTTP and Compose services were reported to serve byte-identical updated console assets, with Compose control healthy. No public cloud deployment is claimed. See [verification](verification.md#workflow-and-inspection-checks).
