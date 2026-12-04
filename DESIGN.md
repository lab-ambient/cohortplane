---
name: Cohortplane
description: A precise control plane for independent health AI data nodes
colors:
  slate: "#43596b"
  slate-hover: "#2d4151"
  paper: "#f8f8f5"
  surface: "#fff"
  ink: "#222a30"
  muted: "#616b73"
  line: "#d8dde0"
  pale: "#edf0f2"
  focus: "#a3483d"
  danger: "#a23327"
  field-border: "#b8c3ca"
  selected: "#e6ebee"
  toast: "#232e38"
  toast-error: "#81392f"
typography:
  display:
    fontFamily: "Manrope, sans-serif"
    fontSize: "56px"
    fontWeight: 500
    lineHeight: 1.15
    letterSpacing: "-0.035em"
  headline:
    fontFamily: "Manrope, sans-serif"
    fontSize: "40px"
    fontWeight: 500
    lineHeight: 1.15
    letterSpacing: "-0.035em"
  title:
    fontFamily: "Manrope, sans-serif"
    fontSize: "23px"
    fontWeight: 550
    lineHeight: 1.3
    letterSpacing: "-0.025em"
  body:
    fontFamily: "Manrope, sans-serif"
    fontSize: "14px"
    lineHeight: 1.65
  label:
    fontFamily: "Manrope, sans-serif"
    fontSize: "12px"
    fontWeight: 650
  metric:
    fontFamily: "Manrope, sans-serif"
    fontSize: "28px"
    fontWeight: 550
rounded:
  control: "5px"
  surface: "10px"
spacing:
  action-gap: "10px"
  compact: "12px"
  standard: "20px"
  section: "24px"
  panel: "26px"
  network: "28px"
components:
  button-primary:
    backgroundColor: "{colors.slate}"
    textColor: "{colors.surface}"
    rounded: "{rounded.control}"
    padding: "10px 18px"
  button-primary-hover:
    backgroundColor: "{colors.slate-hover}"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.slate}"
    rounded: "{rounded.control}"
    padding: "10px 18px"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    rounded: "{rounded.control}"
    padding: "10px 18px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "11px 12px"
  form-panel:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.surface}"
    padding: "26px"
  navigation-active:
    backgroundColor: "{colors.selected}"
    textColor: "{colors.slate-hover}"
    rounded: "{rounded.control}"
    padding: "10px 13px"
  status:
    textColor: "{colors.slate}"
    typography: "{typography.label}"
---

# Design System: Cohortplane

## Overview

**Creative North Star: "Independent Evidence, Precisely Connected"**

Cohortplane inherits Lab Ambient’s porcelain, graphite, slate and Manrope, with a distinct connected-plane identity. Fine rules, flat controls and open ledgers make distributed execution inspectable without suggesting clinical authority.

This is an operational console: real node availability, run progress and provenance carry the visual emphasis. The source of truth is `src/cohortplane/console/style.css`, with behavior in `app.js`, structure in `index.html` and identity in `mark.svg`.

**Key Characteristics:**
- Porcelain fields and restrained slate actions
- Manrope for headings, controls and operational data
- Ruled ledgers and visible provenance
- Flat surfaces with small control corners

## Colors

### Primary
Slate identifies primary actions, run states and the connected-plane mark. Deep slate provides primary hover and selected-navigation text.

### Neutral
Porcelain holds the page; white holds forms. Graphite carries content, muted gray supports it, and fine cool rules divide records. Pale slate groups the network overview; the selected fill marks the active route. Field borders remain stronger than ordinary separators.

Warm focus outlines distinguish keyboard position. Danger text identifies failed or cancelled execution and persistent form errors. Toasts invert to dark slate, with a warm dark error variant. These are semantic signals rather than additional brand accents.

**The Signal Rule.** Reserve color emphasis for actions, selection and meaningful execution state; keep ordinary content graphite.

## Typography

Manrope is locally served as a variable font (200–800), with sans-serif fallback and font synthesis disabled. Frontmatter records desktop roles. The login display reduces to (44px), route headings to (32px), and section titles to (21px) at the mobile breakpoint. Subheadings use (16px), weight (650); the network gateway heading uses (24px), weight (500). Paragraphs stop at (72ch). Labels above inputs use weight (600); small supporting text and table headings use (12px). Metrics and ledgers use tabular numerals. Code uses (12px); editable JSON uses monospace at (13px).

**The One Family Rule.** Use Manrope for operational text and reserve monospace for identifiers and raw structured input.

## Layout

The desktop shell pairs a sticky, viewport-height sidebar (230px) with a flexible main column capped at (1600px). Main padding is (46px 44px 20px). At (1050px) the sidebar narrows to (190px), main padding becomes (34px 26px), and application actions move beneath their description.

At (680px), the shell becomes a single column. The sidebar becomes a static top region with wrapped navigation and every destination available. Its bottom tagline is hidden; the main footer remains in document flow. Main padding becomes (28px 20px). Fields, application rows and the two-column network composition stack. Action groups wrap. Metrics flex and wrap rather than enforcing a fixed column count.

Tables remain semantic tables with internal overflow containers; cells preserve single-line comparison, while audit detail can wrap. Page-level horizontal overflow is not the table strategy. Form fields use two equal columns with (20px) gaps before stacking. The login is centered at (680px) maximum width, with (80px 28px) padding and reduced mobile top padding (40px).

**The Ruled Evidence Rule.** Align operational records and separate them with fine rules so execution details remain inspectable.

## Elevation & Depth

There are no box shadows, floating cards or modal backdrops in the implemented console. White forms, pale network fields, thin separators and dark status messages establish depth. The fixed toast sits above content through positioning, not a shadow. The run inspector is an inline region with a stronger slate top rule.

**The Flat Surface Rule.** Use tonal contrast and fine borders for hierarchy rather than decorative elevation.

## Shapes

Controls and navigation use small control corners; form panels use the larger surface corner. Ledgers and network fields stay square. The connected-plane SVG has a (40 × 40) viewBox and (2px) slate strokes: a diamond-shaped top plane, two lower connected planes and vertical side connections. It appears at (40px) on sign-in and (32px) in the shell. It is not Somafold’s folded-S mark.

## Components

### Buttons
Primary actions use slate with white text; secondary actions use a transparent fill and line border; quiet actions use muted text and transparent borders. Hover deepens the primary fill or gives secondary and quiet actions a pale fill. Standard controls have (44px) minimum height and weight (650). Disabled buttons use (0.5) opacity and a not-allowed cursor. Compact ledger actions use (36px) minimum height. All keyboard controls share a (3px) warm outline offset by (3px). There is no custom animated press transition.

### Inputs / Fields
White fields use a (1px) field border, control corners and (44px) minimum height. Labels sit above fields with a (7px) gap. Textareas have a (160px) minimum height. Node checkboxes use native controls with slate accent. Failed form submissions append a persistent, focused alert beneath the actions; values remain available for correction. Run forms include Refresh node status to recover from unavailable selected nodes.

### Cards / Containers
Form panels use a fine border and surface corners; mobile padding reduces to (20px). The network overview uses pale fill and square edges with (28px) padding, reducing to (20px). Empty states use top and bottom rules, a heading and a concrete next step rather than fabricated records.

### Navigation
Eight text destinations persist within the workspace shell. The active link exposes `aria-current="page"`, a pale selected fill, deep slate text and weight (650). Hover uses the pale fill. Mobile links wrap at (13px) type and (40px) minimum height. A skip link becomes visible on focus. The main and detail regions can receive programmatic focus.

### Status and recovery
Statuses are text, not pills or unlabeled colored dots. Failed and cancelled states add danger color. General status messages use a seven-second `role="status"` toast; form failures also remain as a focused `role="alert"`. Node-unavailable guidance tells the operator to reconnect or choose another node, refresh node status and retry. Failed run details expose retry when the operator has write permission.

### Run evidence
The inspector keeps the selected run, dataset, immutable model lineage, aggregate metrics and per-node job ledger together. Recorded dataset provenance is displayed beside the metrics; historical runs without it show an explicit verification notice. Provenance labels research data and cannot be treated as clinical validation. Numbers reflect API results; the console does not simulate activity. Reduced-motion rules disable transitions and smooth scrolling; the current visual system adds no decorative animation.

## Do's and Don'ts

### Do:
- Do use tabular numerals for measurements and ledgers.
- Do retain visible keyboard focus and reduced-motion support.
- Do preserve actionable errors and entered form values.
- Do keep dataset provenance and research limitations beside run metrics.
- Do use Cohortplane’s connected-plane mark.

### Don't:
- Don’t substitute the Somafold folded-S identity.
- Don’t add decorative elevation to ordinary surfaces.
- Don’t fabricate metrics, node activity or clinical validation.
- Don’t make the whole page scroll horizontally to accommodate a table.
