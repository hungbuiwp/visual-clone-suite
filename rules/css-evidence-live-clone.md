---
trigger: model_decision
description: "Use CSS Evidence Engine for live-site cloning such as a.com to a.local: extract matched source CSS, resolved computed styles, inherited variables, pseudo-elements and geometry from the same section/state/viewport; compare REF vs DEV; then translate differences into native architecture fixes plus minimal scoped CSS."
---

# Live Clone CSS Evidence Rule

For a live REF and live DEV:

1. **Capture Settled State & Viewport**:
   - Scroll target section into view and wait for IntersectionObserver, lazy images, and carousel/slider hydration (e.g., Flickity `.flickity-enabled`) before capture.
   - Capture at identical viewport dimensions, scroll positions, and pseudo/interactive states on both REF and DEV.
   - **Clean Section Screenshot Protocol**: When capturing individual section screenshots, temporarily hide or suppress fixed/sticky overlay elements (`header`, `#header`, `[style*="position: fixed"]`, floating call/chat widgets) to prevent them from contaminating the section screenshot bounding box.

2. **Extract Matched CSS & Computed Evidence**:
   - Execute in-browser stylesheet inspection (walking `document.styleSheets` and matching rules against the section subtree).
   - Capture matched authored rules, pseudo-classes (`:hover`, `:active`, `:focus`), pseudo-elements (`::before`, `::after`), `@media`, and `@supports`.
   - Extract resolved computed styles (`getComputedStyle`) and bounding box geometry (`getBoundingClientRect`) for all key semantic nodes.
   - For navigation controls and mega-menus: extract SVG fill/paths, icon background assets, and dropdown container margin gutters (identifying negative margin shifts).
   - Run `css_used.py` (with `--cdp --bundle --real-chrome` when auditing complex cascades) to detect `important_clobbers_responsive` (fixed-px `!important` clobbering `clamp()`/`@media` at intermediate `1024px` widths), `escaped_pseudo_content_leak` (`::before` double-escaped backslash), and `duplicate_important_collision`.
   - When the reference or target requires an authenticated session or real OS scrollbar / DirectWrite GPU rendering, use `--real-chrome` or `real_browser_bridge.py` (`vendor/real-browser-mcp` + `vendor/css-used-ext`).

3. **Map Nodes Semantically**:
   - Map semantic nodes using text content, role, media identity, and spatial geometry—never rely on arbitrary vendor class names alone.

4. **Identify Compounded Spacing Antipatterns**:
   - Check if reference uses a flat content container (`#content`) with discrete spacing elements versus nested section padding.
   - Never layer `[section padding="..."]` on top of heading margins and gap elements; default to `[section padding="0px"]` when matching flat reference layouts.

5. **Compare Resolved Properties & Geometry**:
   - Compare REF vs DEV used CSS and computed metrics to pinpoint exact layout discrepancies (padding, margin, font sizes, colors, line heights, border radius).

6. **Prioritize Native Architecture Over CSS Hacks**:
   - Treat REF authored CSS as provenance/evidence, not a blind copy target.
   - Repair query count, shortcode parameters, slider settings, and Flatsome native structure before writing CSS.

7. **Generate Scoped Residual CSS**:
   - Generate minimal, isolated scoped CSS (prefixed with section/block ID) only for high-confidence residual deltas.

8. **Recapture & Run Deterministic Visual QA**:
   - Recapture side-by-side evidence and rerun the fail-closed visual QA auditor.
   - A generated CSS patch is never proof of PASS without verified re-capture.

