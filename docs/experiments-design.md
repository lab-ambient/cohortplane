# Experiments design record

The fair-comparison revision follows `.impeccable/briefs/experiments.md` in Read mode. It preserves the porcelain, graphite, slate, Manrope, fine rules and connected-plane mark established by `DESIGN.md` and `.impeccable/design.json`. No tokens or identity rules changed. The existing health-specific DESIGN description is stale positioning text, retained without rewriting design authority.

## Positioning and composition

Experiments leads with data ownership: UCI creators supply the public records, Lab Ambient authors the experiments, and established algorithms remain distinct from Cohortplane's implementation. A ruled attribution ledger precedes paired learning-method results and equivalent-policy decisions. The bounded numeric binary-classification scope and research limitations remain explicit. Compare retains official framework references and states the measured ties and unproven complete-stack advantages.

The existing website typography, slate controls, flat fields and fine rules carry this ordinary extension. Mobile navigation wraps; attribution rows stack; tables scroll within named keyboard-focusable regions. Internal performance measurements move into a native, initially collapsed developer appendix with visible keyboard focus. No new visual world or decorative animation was introduced.

## Evidence presentation

`website/assets/experiments.js` renders the generated `experiments.json`; no illustrative metric stands in for a result. The native Dataset selector switches WDBC, Banknote and Red wine results in a polite live region. Four rows identify Cohortplane FedAvg, official Flower 1.45.0 FedAvg/FedAdam and centralized gradient descent. Tables expose mean accuracy, observed range, log loss and Brier score. Thirty-six paired cases use matched site files, preprocessing, held-out records and training budgets. Cohortplane and Flower FedAvg agree within floating-point tolerance; no predictive advantage is claimed. Fixed configurations have no tuning search, observed ranges are not confidence intervals, and centralized training requires pooled raw records.

The policy table compares Cohortplane, an explicit reference policy and actual MLflow validation with a Lab Ambient custom metadata adapter. All three agree in 39 fixture cases per implementation: six allow and 33 block. The adapter supplies equivalent rules and metadata; this is decision-rule equivalence, not native MLflow serving support or a complete-stack benchmark.

The collapsed appendix retains scalar/NumPy timing bars, HTTP improvements and regressions, writer isolation and simulated-node workflow costs as internal engineering evidence. Numerical labels and method boundaries remain visible when expanded. Fetch failures give recovery guidance and report links. `docs/research/fair-comparison.md` explains attribution, matching and remaining gaps; complete reports live under `docs/research/results/`. These results do not establish clinical suitability, production capacity, reduced operator effort or framework superiority.

## Review evidence

Reviewed implementation: `website/experiments.html`, `website/compare.html`, shared site styling, experiment rendering and generated reports. The fresh reviewer validated all four captures in `.impeccable/review/site/{experiments,compare}-{1440,390}.png`. Disposition: **ship; no material issues**. `.state/comparison-detector.json` contains `[]`; no material fixes were requested.

Root verification passed `tests/site-browser.mjs` across all five pages at 1440, 390 and 320 pixels, including dataset selections and appendix behavior. Source-hash/report provenance and lint checks were clean. Raw reports confirmed 36 paired method cases, 39 policy cases per implementation and the stated ties. This documentation pass records supplied review and verification evidence; it did not rerun benchmarks or establish deployment of the revision.
