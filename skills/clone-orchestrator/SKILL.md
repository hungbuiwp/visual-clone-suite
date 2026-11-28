---
name: clone-orchestrator
description: Universal workflow for cloning or recreating a website/page/section from Figma, screenshots, or a live reference. Use for WordPress/Flatsome, Elementor, HTML/CSS, or other existing project stacks. Builds reference-first, then invokes visual QA autofix until deterministic PASS.
---

# Clone Orchestrator

Keep this workflow universal. Project-specific implementation choices belong to the
current project, not this skill.

## Start

1. Identify reference mode: Figma / live site / static screenshot.
2. Identify the target project and its existing stack before changing files.
3. Create `.visual-clone/session.json` in the workspace with `active: true` and
   `status: "RUNNING"`.
4. Inventory the page: sections, repeated components, assets, interactive states,
   responsive references.
5. Build a small implementation plan before editing.

## Build

- Flatsome target: generate the structure with `flatsome-architect/scripts/ref_to_flatsome.py`
  (live REF: `analyze --split-sections`; screenshot/Figma: hand-written `blueprint.json` → `emit`),
  then `lint_ux_builder.py --blueprint` must PASS. See `flatsome-architect/references/37-ref-to-ux-conversion.md`.
- Reproduce structure before decoration.
- Reuse the project's native architecture when practical.
- Do not hard-code project-specific assumptions from previous sites.
- Work section-by-section when the page is large.
- Preserve reference text, media, ordering, states, and responsive behavior.
- When Figma structured data exists, prefer exact geometry/style metadata over guessing.

## QA handoff

After a section/page is implemented, invoke `visual-qa-autofix` (v11):

```text
give the Flatsome section a stable class (Section > Advanced > Class: clone-<name>)
→ section_parity.py  REF selector vs .clone-<name>, desktop + mobile
→ structural actions → section_parity.py --fix → apply verified-patch.css
→ re-measure → gatekeeper.py → qa-pass-certificate.json
```

The build is not complete because it renders successfully. Completion requires the
gatekeeper certificate. Parity is never judged by looking at screenshots.

## If QA exposes architectural mismatch

Do not keep stacking CSS patches. If two high-confidence CSS attempts fail on the
same structural issue, rebuild the component/markup to match the reference.

## Stack references

Read only the relevant stack note when necessary:

- Flatsome / UX Builder target → invoke the `flatsome-architect` skill.
- `references/stacks/flatsome.md` (legacy pointer if present)

More stack modules can be added later without enlarging this skill.

## Finish

Only after QA PASS:

- set `.visual-clone/session.json` to `active: false`, `status: "PASS"`;
- preserve QA artifacts for regression/debugging;
- report the actual files/sections changed.


## Flatsome handoff

When the existing target stack is Flatsome, invoke `flatsome-architect` before building
sections. Use its native-element decision rules, then hand the rendered result to
`visual-qa-autofix`. Project-specific dimensions/content remain in the current project;
do not write them back into the global Flatsome skill.

## 8.2 routing rule

For Flatsome targets, load `flatsome-architect` before choosing page architecture.

During repair, route QA failures back to Flatsome ownership:

```text
Section → section background/height/padding
Row/Column → major width/grid/gap
Stack → inline direction/alignment/gap
Banner/Text Box → positioned hero/banner
UX Block → reusable/injected content
Header Builder/Menu → navigation
WooCommerce/Product elements → product/shop behavior
child theme/plugin/hook → persistent custom behavior
```

Do not let QA become a separate reporting phase. A FAIL automatically returns to implementation.


## Live-site CSS Evidence route (V8.3)

For `a.com → a.local`, load `references/live-site-css-evidence-v83.md`.

```text
section_parity.py does all of this in one run (v11):
REF + DEV captured in the same browser → framework-agnostic node matching
→ property-level delta with ±2px tolerance → structural actions vs CSS fixes
→ --fix: injection-verified, minimal, breakpoint-scoped patch → re-measure
```

`extract_css_evidence_v83.mjs` / `compare_css_evidence_v83.py` are legacy diagnostics
(they need `npm i playwright` and never certify PASS).

Do not paste the source site's stylesheet wholesale into Flatsome.


## Measurement-first architecture route (V9.0)

For Flatsome:

```text
measure first
→ load flatsome-architect
→ choose native architecture
→ lint Builder content
→ build
→ CSS Evidence / Figma evidence
→ visual QA
→ repair loop
```

Do not begin by guessing margin/padding from memory.


## V10 evidence-first entry gate

Before building a critical page/section:

```text
clone-evidence-engine
→ reference lock
→ section contract
→ flatsome-architect
→ implementation
→ visual-qa-autofix
```

For multi-page jobs, build a route/template matrix first so shared Header/Footer/UX Blocks
are repaired once at the correct owner layer.
