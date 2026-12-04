# Product website

The independent, English-language product showcase lives in `website/`. It is a static five-page site, separate from the authenticated Python-served console. It explains Cohortplane's research workflow and directs visitors to local setup and source documentation. It does not connect to the control-plane API or operate a live network.

## Architecture and pages

There is no build step or frontend framework. Each HTML file includes the shared header, navigation and footer directly; keep those copies consistent when editing them. All five pages identify the product as **Cohortplane by Lab Ambient** and expose one current navigation destination through `aria-current="page"`.

| File | Purpose |
| --- | --- |
| `website/index.html` | Product introduction, setup action, four-stage illustrative network preview and current model scope. |
| `website/platform.html` | Nodes, training, evaluation, local serving, developer interfaces and research/security boundaries. |
| `website/developers.html` | Git/Docker Compose setup, local owner credential instructions, experiment guidance, public-data reproduction and documentation links. |
| `website/experiments.html` | Attribution-first paired Flower/centralized method results, equivalent-policy decisions and a collapsed internal performance appendix. |
| `website/compare.html` | Qualified comparison with Flower, NVIDIA FLARE and OpenFL, linked official sources, current gaps and measured ties; neither matched methods nor equivalent policies establish complete-stack superiority. |

`website/assets/site.css` owns this surface's presentation. `site.js` imports the local `icons.js` SVG renderer and implements the preview and copy action. The connected-plane mark, Manrope variable font and its license are bundled locally. No remote font service is required.

## Visual continuity

The surface extends the existing Lab Ambient world: porcelain background, graphite text, slate actions, Manrope, fine rules, flat pale fields and the connected-plane mark. Its Persuade composition uses larger headings and an illustrated network beside the home introduction. These page-specific decisions are recorded in `.impeccable/briefs/website.md`; they do not replace the console's design authority in `DESIGN.md` or `.impeccable/design.json`.

The main content is capped at 1440px with percentage gutters. At 1000px spacing and network details tighten; at 700px navigation wraps, two-column sections stack and document links become a single column. The comparison table retains its own horizontal scrolling region, keyboard focus and mobile scroll guidance. Skip links, visible focus, text-based state and reduced-motion rules remain available.

The console's `src/cohortplane/console/index.html` removes the “Independent by design” tagline and adds Lab Ambient ownership and public-site links at sign-in, in the sidebar and in the footer. This does not change console authentication or routing.

The site now positions Cohortplane as domain-neutral distributed AI infrastructure for model teams and independent data owners. Health remains one measured example alongside document authentication and product quality. Console sign-in, overview and workflow copy use the same audience and record/entity terminology; workflow and authentication remain unchanged. The bounded logistic runtime remains explicit. The pre-existing health-specific description in `DESIGN.md` is stale positioning text; that file and its sidecar remain unchanged visual authorities. See `docs/experiments-design.md`.

## Interactions and paths

The home preview has Connect, Train, Evaluate and Deploy buttons. Selecting a stage updates its `aria-pressed` state, explanatory title, description and flow label. The explanatory region is a polite live region. The diagram remains illustrative: no real records, jobs, metrics or deployment operations are generated.

“Copy commands” copies the initial clone/change-directory/Compose block on the Developers page. A status region reports success or tells visitors to select and copy manually when the Clipboard API is unavailable or denied. The owner-token command remains a separate visible instruction; it is not included in that copy action.

The Experiments page leads with third-party UCI dataset ownership, Lab Ambient experiment authorship and the distinction between established algorithms and our implementation. `website/assets/experiments.js` renders the generated `experiments.json`. A native Dataset selector switches WDBC, Banknote and Red wine tables comparing Cohortplane FedAvg, official Flower 1.45.0 FedAvg/FedAdam and a centralized gradient-descent reference. Tables show mean accuracy, observed range, log loss and Brier score across matched configurations; ranges are not confidence intervals. All 36 paired cases tie with Flower FedAvg within floating-point tolerance. These fixed configurations are not a best-tuned leaderboard or a runtime speed comparison.

The policy table compares the actual Cohortplane engine, an explicit reference predicate and MLflow 3.18.0 with a custom Lab Ambient metadata adapter. All agree across 39 synthetic fixture cases per implementation. The adapter is integration code, not native MLflow metadata discovery or serving enforcement. The page explicitly leaves complete-stack superiority and reduced operating effort unproven.

A native `details` element keeps scalar/NumPy training bars and HTTP, writer-isolation and simulated-node performance results collapsed in a developer appendix. They describe our implementation's engineering measurements, not competitor rankings. Result tables retain named, focusable horizontal scrolling regions; dataset changes update polite live content. Loading and report-fetch failure have explicit status text. Attribution, reproduction and complete report links lead to `docs/research/fair-comparison.md` and `docs/research/results/`.

Internal links use sibling HTML filenames; stylesheet, script, icon and font paths are relative. This permits hosting beneath a GitHub Pages project prefix without a router or URL rewriting. Repository, documentation, license and competitor links are absolute external URLs. Console links target the public address, `https://lab-ambient.github.io/cohortplane/`.

## Local preview and deployment

From the repository root, serve the static directory:

```sh
python3 -m http.server 8796 --directory website
```

Open `http://127.0.0.1:8796/`. Use HTTP rather than opening the HTML files directly so the JavaScript module imports load normally.

`.github/workflows/pages.yml` defines GitHub Pages publication. It runs on manual dispatch or a push to `main` affecting `website/**` or the workflow itself. It checks out the repository, configures Pages, uploads only `website/`, and deploys that artifact to the `github-pages` environment. It grants contents-read, Pages-write and OIDC-token-write permissions and cancels earlier runs in the `pages` concurrency group. The repository must use GitHub Actions as its Pages publishing source.

The static website was published at [lab-ambient.github.io/cohortplane](https://lab-ambient.github.io/cohortplane/) by [successful Pages workflow run 47284982952](https://github.com/lab-ambient/cohortplane/actions/runs/47284982952). This publishes the showcase only; the runtime and authenticated console remain self-hosted. That earlier four-page publication passed browser checks and byte comparison; see `docs/verification.md`. It does not establish deployment of the current five-page extension, which requires its own publication verification.

## Verification

With the HTTP server running and Playwright plus Chromium available:

```sh
node tests/site-browser.mjs
```

The test accepts `SITE_URL` (default `http://127.0.0.1:8796/`), `PLAYWRIGHT_MODULE` and `CHROMIUM_PATH`. Set `SITE_URL` to a served project-prefix URL, ending in `/`, to exercise relative links under that prefix.

The test visits all five pages, checks one current navigation item and header ownership, and checks page overflow at 1440px, 390px and 320px. It exercises all preview stages, the primary setup link, clipboard feedback, the initially collapsed appendix and its three training comparisons, all three paired dataset selections, attribution and equivalent-policy results, and fails on browser exceptions or HTTP resource responses of 400 or higher. It saves full-page 1440px and 390px captures to `.impeccable/review/site/`.

The fair-comparison revision's fresh visual review validated `.impeccable/review/site/{experiments,compare}-{1440,390}.png`: **ship; no material issues**. The comparison detector report, `.state/comparison-detector.json`, contains `[]`. Root verification passed all five pages at 1440, 390 and 320 pixels; report/source-hash provenance and lint checks were clean. Raw reports contain 36 paired method cases and 39 policy cases per implementation, with the reported ties confirmed. The earlier extension's ten website and four console captures remain historical evidence, not this revision's review scope.

`.github/workflows/verify.yml` runs the website browser test in `contracts-and-runtime`, after installing Playwright/Chromium, regenerating the website summary and checking it for drift. Its separate `matched-comparisons` job installs the locked comparison environment, runs both comparison benchmarks and uploads their raw JSON reports. The Pages publication workflow does not itself run the browser test. Local checks and configured CI jobs do not establish publication of this revision; verify the deployed site and workflow result separately.

The browser test accepts either clipboard success or the manual-copy fallback; it does not independently force both branches or validate every external link. Review scope is the supplied brief, implementation and captured desktop/mobile output; no separate composition mockup is asserted.
