# Evidence and validation design

## Overview

Evidence and Validation extend the existing Cohortplane console world: “Independent Evidence, Precisely Connected.” This is an ordinary surface extension. `DESIGN.md` and `.impeccable/design.json` remain the design authority and are preserved. Implementation lives in `src/cohortplane/console/evidence.js`, `style.css` and `app.js`; product intent is recorded in `PRODUCT.md` and `.impeccable/briefs/evidence.md`.

Evidence presents a current runtime decision with its dependencies and repair reasons. Validation turns unresolved scopes into reviewable evaluation jobs. Counts, checks, costs and eligibility come from API state. Research eligibility is explicitly distinct from clinical certification; membership and measurement semantics remain data-owner declarations.

## Colors

The extension reuses porcelain page backgrounds, graphite text, muted supporting copy, slate actions and cool fine rules. Pale slate groups governance, scope selection, reasons and budget summaries. Eligible states use slate; blocked states use the existing danger color. Both include readable status text and an outline icon, so color is supplementary. No new palette or decorative elevation is introduced.

## Typography

Locally served Manrope retains the inherited heading, body and label hierarchy. Dependency names use compact bold text (13px, reducing to 12px on mobile); scope facts use tabular numerals (19px). Identifiers wrap rather than widening the page. Status labels use (12px) text. Authored outline icons connect measurement, cohort, model, evidence and actions to the existing console vocabulary.

## Layout

Evidence begins with project governance, followed by a capability scope selector and inline inspector. Desktop uses a (230px) scope column and flexible detail column, with (26px) inspector padding. The four-part dependency strip places Measurement, Cohort, Model and Evidence in reading order. Facts, evaluation rules, recorded checks and research limitations follow; measurement and cohort definition disclosures sit below.

At (1050px), scope navigation narrows to (190px), the dependency strip becomes two columns, and governance stacks. At (680px), scopes stack above the inspector, padding reduces to (20px), inspector headings and status stack, and validation rows and budget summaries become vertical. Existing shell navigation wraps above the page; inline forms use the inherited single-column mobile layout. Check tables retain internal horizontal scrolling in a named, keyboard-focusable region with visible scrolling guidance.

## Elevation & Depth

Fine borders and tonal fields carry hierarchy. The selected scope is white against the pale selector; the inspector remains inline. Forms use the existing white bordered panel. There are no new shadows, overlays or decorative motion.

## Shapes

Reuse inherited small control corners, larger form-panel corners and square ruled workspaces. Scope buttons have a visible selected border and `aria-pressed` state. Existing warm keyboard focus outlines remain visible across controls.

## Components

- **Governance:** describes mixed research mode or project-wide evidence enforcement. The policy action is available to administrators; copy explains the consequences for unmanaged deployments.
- **Scope inspector:** exposes selected-site count, minimum records, validity window, estimated units and rules. Blocked reasons remain visible. A recorded-check disclosure shows per-site and pooled observations, Pass/Fail text, evaluation time, expiry and a source-run action. Authorized operators can revoke evidence, scopes or definitions.
- **Versioned definitions:** native disclosures show Current, Superseded or Revoked state, identifiers and definition details. Replacement references stay inspectable.
- **Inline forms:** measurement, cohort, scope and draft-plan forms reuse labeled native controls and the existing error treatment. Scope creation gathers model, measurement, cohort, dataset, required sites, accuracy, minimum records, validity, priority and cost. Drafting and launching a plan are separate actions.
- **Validation plans:** ruled plan sections show execution status separately from each scope’s current eligibility. A pale budget strip reports estimated units and selected/excluded counts. Rows show priority and cost; disclosures explain exclusions. Drafts with selected scopes expose the launch action, and existing runs expose inspection actions. “Evaluations completed” does not imply eligibility.
- **Entry points:** the overview links into Evidence. Product and Platform pages extend their existing sections with evidence infrastructure and runtime gating copy. The Product page links to `platform.html#evidence`; Platform describes versioned definitions, per-site checks, expiry, deterministic planning and research limitations using its existing pale scope panel.

## Do's and Don'ts

Keep decisions, reasons and provenance together. Preserve actual API state, permission-aware actions, keyboard access, native disclosures and entered form values after errors. Explain estimated budget units as planning inputs, not money spent. Do not imply verified cohort membership, learned information gain, broader model-engine support or clinical validity.

## Review evidence

All 12 requested PNG captures decode successfully, have the expected (1440px) or (390px) width, and contain the intended rendered surface. Full-page desktop/mobile captures show the scope selection, inspector, forms and plans adapting without a new visual language. Evidence files are relative to `.impeccable/review/`:

| Surface | Desktop capture | Mobile capture |
| --- | --- | --- |
| Eligible scope and recorded checks | `evidence/eligible-1440.png` | `evidence/eligible-390.png` |
| Blocked scope and reasons | `evidence/blocked-1440.png` | `evidence/blocked-390.png` |
| Inline scope form | `evidence/scope-form-1440.png` | `evidence/scope-form-390.png` |
| Validation plans | `evidence/plans-1440.png` | `evidence/plans-390.png` |
| Product site | `site/index-1440.png` | `site/index-390.png` |
| Platform site | `site/platform-1440.png` | `site/platform-390.png` |

Finish reviewer disposition: **Ship — no material issues.** Screenshot validation documents rendered output; it does not independently establish backend correctness. The pre-existing navigation count in `DESIGN.md` is stale; it is recorded here without repairing or rewriting the established design files.
