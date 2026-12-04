# Experiments design record

The cross-domain extension follows `.impeccable/briefs/experiments.md` in Read mode. It preserves the porcelain, graphite, slate, Manrope, fine rules and connected-plane mark established by `DESIGN.md` and `.impeccable/design.json`. No tokens or identity rules were changed. The existing health-specific DESIGN description is stale positioning text, retained here without rewriting design authority.

## Positioning and composition

Cohortplane now addresses model teams and independent data owners across domains. Health is an example rather than a core dependency. Sign-in, overview and workflow copy reflect that audience while preserving console operations. Public pages retain explicit research/runtime boundaries; the implemented engine remains bounded numeric binary classification.

Experiments is the fifth public destination. Its opening establishes local CPU scope and links methods, followed by production-path training comparisons, a dataset selector, operational results and reproduction boundaries. Existing website spacing, typography and flat surfaces carry the extension. On mobile, navigation wraps, charts fit the column and tables scroll inside named keyboard-focusable regions.

## Evidence presentation

`website/assets/experiments.js` renders `experiments.json`; no generated activity or illustrative metric stands in for a result. Scalar and NumPy bars use each workload's measured median, scaled within the pair, with visible millisecond labels and speedup. Nine warmed calls include dataset reading, hashing and validation plus ten training steps. The page states numerical agreement and local timing limitations.

The native Dataset selector switches WDBC, Banknote and Red wine summaries. Tables expose shuffled and label-skewed mean accuracy, observed range, majority baseline and mean log loss. Ranges describe runs, not confidence intervals. Training-only normalization, binary wine target and gate-test threshold limitations remain adjacent to the results. Selection updates a polite live region; fetch failures give a recovery message and report link.

Operational tables expose both improvements and regressions in loopback HTTP throughput and latency. Writer-isolation trials, sequential simulated-node workflow cost, governed inference/revocation, aggregation agreement and crash recovery have explicit method boundaries. Links lead to `docs/research/general-infrastructure.md` and complete reports under `docs/research/results/`. They do not imply clinical suitability, sustained production capacity or a full competing-runtime benchmark.

## Review evidence

Reviewed implementation: `website/{index,platform,developers,experiments,compare}.html`, shared site styling and experiment assets, console sign-in/overview wording, product contract and experiment brief.

All 14 supplied captures were visually inspected and validated: `.impeccable/review/site/{index,platform,developers,experiments,compare}-{1440,390}.png` and `.impeccable/review/journey/{login,overview}-{1440,390}.png`. Desktop and mobile preserve hierarchy, readable labels, visible methods and local table scrolling. Fresh reviewer disposition: **ship; no material issues**. Detector findings: `[]`.

`tests/site-browser.mjs` covers five routes at 1440, 390 and 320 pixels, navigation ownership, page overflow, preview controls, setup/copy feedback, measured chart loading, all dataset choices and browser/resource errors. The screenshots show the default dataset; the browser interaction checks cover alternate selections. This documentation pass reviewed existing evidence and did not rerun benchmarks or assert a new public deployment.
