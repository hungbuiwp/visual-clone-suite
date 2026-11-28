# Changelog

## 11.11.0 — Default Real Google Chrome (`channel="chrome"`), 10-Band Pixel Breakdown, Dynamic `transitionMs`, `real-browser-mcp` A11y Snapshot & `convUrlToAbs`

- **Default Real Google Chrome (`channel="chrome"`) Priority (`section_parity.py`)**:
  - `launch_browser(pw, prefer_real_chrome=None)` now defaults to Real Google Chrome (`channel="chrome"`, hardware GPU DirectWrite font rasterization, native Windows `15px` scrollbars) first whenever installed on the host, falling back automatically to bundled `playwright-chromium` or `msedge` (or when `VCS_BROWSER=chromium` is set). Eliminates false font-metric and `100vw` scrollbar width drift between headless `SwiftShader` Chromium and real user browsers.
- **10-Band Horizontal Pixel Breakdown (`Mahanaicoach/ai-site-cloner` -> `section_parity.ten_band_breakdown`)**:
  - Splits every REF vs DEV section/viewport comparison into 10 horizontal bands (`0-10%` .. `90-100%`), reporting per-band pixel match %, diff pixel count, mean ΔE, and `worst_band` in `parity-report.json` (`viewports[i].ten_band_breakdown`) and `parity-report.md`.
- **Dynamic `transitionMs` Settlement Wait (`Mahanaicoach/ai-site-cloner` -> `section_parity.JS_TRANSITION_MS`)**:
  - `capture_hover()` and `run_actions()` now compute each interactive element's real `transitionDuration + transitionDelay` in milliseconds and wait for the CSS transition to finish settling before reading computed hover/active styles.
- **Compact Accessibility Tree Snapshot (`ofershap/real-browser-mcp` -> `section_parity.JS_A11Y_SNAPSHOT` & `real_browser_bridge.extract_a11y_snapshot`)**:
  - Captures semantic interactive nodes (`role`, `name`, `tag`, `href`, `disabled`, `ref="e0..eN"`) in `ref-<w>.json` / `dev-<w>.json` (`a11y_snapshot`), summarizes `a11y_summary` (`ref_count` vs `dev_count`) in `parity-report.json`, and exposes `extract_a11y_snapshot()` in `real_browser_bridge.py`.
- **`painty/CSS-Used-ChromeExt` Full WebKit/Blink Pseudo-Element Filtering & `convUrlToAbs` URL Normalization (`css_used.py`)**:
  - Expanded `STATE` and `PSEUDO` regexes with `:fullscreen`, `:in-range`, `:out-of-range`, `:empty`, `::-webkit-scrollbar*`, `::-webkit-details-marker`, `::-webkit-resizer`, `::-moz-focus-inner`, and added `convUrlToAbs` to normalize relative `url(...)` paths in `@font-face` and matched CSS rules to absolute URLs against the stylesheet `href`.
- **Selftest**:
  - Added `K_ten_band_and_a11y_snapshot` to `run_selftest_v11.py` (35/35 checks pass).

## 11.10.0 — Real Google Chrome, `real-browser-mcp` bridge, `CSS-Used-ChromeExt` AST bundle & cascade conflict detector

- **Real Google Chrome (`--real-chrome` / `VCS_BROWSER=chrome`) & `real_browser_bridge.py`**:
  - `section_parity.py`, `page_parity.py`, and `css_used.py` now accept `--real-chrome` (or `VCS_BROWSER=chrome`) to launch Real Google Chrome (`channel="chrome"`, hardware DirectWrite GPU font rasterization, native Windows `15px` scrollbars) instead of bundled headless Playwright Chromium (`SwiftShader` CPU, `0px` overlay scrollbars).
  - Bundled `ofershap/real-browser-mcp` (`scripts/vendor/real-browser-mcp/`) and `real_browser_bridge.py` for inspecting live authenticated Chrome sessions (`ws://localhost:7225`) and launching persistent contexts with `real-browser-mcp` + `CSS-Used-ChromeExt` extensions (`--with-extensions`).
- **Cascade & Specificity Conflict Detector (`css_used.detect_cascade_conflicts`)**:
  - Automatically detects and reports in `parity-report.md`, `parity-report.json`, and `responsive.json`:
    - `important_clobbers_responsive`: fixed-px `!important` rules with higher specificity overriding responsive `clamp()`, `vw`, or `@media` declarations at intermediate viewports (e.g., `1024px`).
    - `escaped_pseudo_content_leak`: `::before` / `::after` icon rules with double-escaped literal backslashes (`content: "\\e900"`).
    - `duplicate_important_collision`: competing `!important` declarations with different values on the same element and property.
- **CDP `CSS.getMatchedStylesForNode` & Compiled `painty/CSS-Used-ChromeExt` Bundle (`scripts/vendor/css-used-ext/content.js`)**:
  - Added `extract_cdp_cascade(page, sel)` (`--cdp`) to query Blink's native C++ cascade via Chrome DevTools Protocol.
  - Added `extract_ext_bundle(page, sel)` (`--bundle`) to inject the compiled `CSS-Used-ChromeExt` PostCSS AST bundle (`window.getCssUsed(el)`).
- **Case Registry & Selftest**:
  - Added 3 generic patterns to `references/case-registry.json`: `responsive-clamp-overridden-by-fixed-important`, `headless-overlay-vs-real-chrome-scrollbar-100vw-delta`, and `double-escaped-pseudo-icon-content-backslash`.
  - Added selftest `J_cascade_conflicts_detected` to `run_selftest_v11.py` (34/34 checks pass).


## 11.9.0 - CSS-used evidence, mutation-tested detection

Goal: an AI clone of A.com or a Figma file always has deviations. Fixing them is usually easy; FINDING all
of them is the hard part.

- **CSS-used engine** (`css_used.py`, integrated into `section_parity.py`). On REF and DEV, it reads in the
  browser every authored rule that styles the section:
  - cross-origin sheets are fetched by the browser and parsed with a constructable `CSSStyleSheet`;
  - `@media` / `@supports` / `@layer` / `@container` / nesting are handled;
  - `:hover` / `::before` are kept with their state;
  - inherited ancestor rules, used `--vars`, `@font-face` and `@keyframes` are included;
  - for each element and property, the winning declaration is computed (importance, layers, specificity,
    order, inline).

  Outputs:
  - `ref-css-used-<w>.css` and `dev-css-used-<w>.css`;
  - a "CSS evidence" section in `parity-report.md` (REF rule vs DEV rule per difference, grouped);
  - a `/* REF: ... */` note on every declaration of the verified patch.

  Engine-injected styles are excluded.
- **Mutation sweep** (`run_mutation_sweep.py`), QA of the QA:
  - 72 visible CSS mutations on neutral fixtures, each captured two ways:
    - live;
    - realistic screenshots (125% scale; JPEG q88 for REF, q72 for DEV).
  - Plus multi-defect pages with 6 defects at once.
  - Detection only counts when a medium/high finding sits on the changed pixels. Identity pairs must PASS.
  - Result: single 72/72 live and 72/72 shot; multi-defect recall 72/72 and 72/72; identity 6/6.
- **Fixes found by the sweep:**
  - The consequence demotion of a layout change is now SPATIAL. It hid independent defects elsewhere
    (heading font, bold menu, colour).
  - New look-in-place veto: pairing findings with no pixel or edge difference at their place are dropped
    (look-alike headings, JPEG noise).
  - New `soft_tone`: blurred dE, plus repetition of small soft blobs. It catches shadows, overlays,
    opacity, thin border colour and repeated corner radius under JPEG.
- **Hygiene x verification:**
  - Hygiene rules are never pruned.
  - When REF has a value for the same side, the hygiene rule takes `max(REF value, hygiene minimum)`.
- All suites pass: v11 33/33, page 7/7, imagediff 5/5 + 29/29 + 18/18 + layout, convert 21/21.

## 11.8.0 — Spill and overlap: section over section, button over text

Problem: on mobile, a fixed-height banner let its form and button run into the next section, and
the button was drawn over that section's heading. Nothing reported it. Each section was measured
alone, and anything outside the section box counted as clipped.

- `ux_hygiene` → `spill` (high): text, buttons, inputs or pills crossing the edge of a box whose
  overflow is visible. The box that is too short is identified, along with any absolute content
  layer inside it.
- `ux_hygiene` → `overlap` (high): text or controls intersecting other text or controls (≥ 20% of
  the smaller area). This is checked inside the section AND against elements of neighbouring sections
  in the same vertical range.
- Fix (viewport and sweep):
  - The box gets `height:auto`, `min-height` set to the designed height, and `max-height:none`.
  - The absolute layer gets `position:relative`, and the box `padding-top:0`.
  - Overlap without spill → a manual action.
- Robustness:
  - A trial patch that collapses the section to 0px no longer crashes the run (`ROOT_COLLAPSED`).
  - In the fix rounds, that batch is excluded. In pruning, the rule is kept.
- Selftest v11 I (neutral `overlap-*.html`, Flatsome-like banner): detected, and fixed by the
  verified patch. Result: v11 33/33; imagediff, page and convert unchanged and passing.

## 11.7.0 — UX hygiene gate: basic UI defects fixed automatically

Problem: mobile sections passed even with basic defects, because the comparison only asked "is DEV
like REF":
- text flush against the screen edges;
- a heading jammed inside its gradient pill;
- a rounded, bordered box with its border cut off at the screen edge;
- justified text with wide gaps between words;
- one word alone on the last line.

- `JS_HYGIENE`, captured on REF and DEV at every viewport. Types:
  - `edge`: text under 10px from the screen edge;
  - `tight`: text inside its own painted box with an inset under max(8px, 0.5em) horizontally or
    max(4px, 0.25em) vertically;
  - `box_edge`: a rounded / bordered / shadowed box touching the screen edge;
  - `orphan`: a single word on the last line;
  - `justify`: justified text in a column narrower than 560px;
  - `small_text`: body text under 12px;
  - `line_height`: line-height under 1.2.
- New `ux_hygiene` gate (recomputed by the gatekeeper). The same defect on the same text in a live REF
  counts as intended.
- Automatic fixes go through the injection-verify loop:
  - edge → `padding-inline` on the Flatsome column that shares the text edge;
  - tight → `padding-inline` / `padding-block` on the painted box;
  - box_edge → `margin-inline` + max-width, skipped when the column already gets a gutter;
  - orphan → `text-wrap: balance` (headings) / `pretty` (paragraphs);
  - justify → left;
  - small text and line-height → readable values.
- Paired sides are written as one rule, so pruning never leaves a one-sided gutter.
- A value measured on REF for the same element wins over the generic hygiene value.
- New reference `references/ux-ui-baseline.md`: measured rules plus a manual checklist (touch targets
  44/48px, spacing scale, line length 45–75ch, states, focus, inputs, font stack). The
  flatsome-architect responsive rule carries the same baseline while building.
- Responsive sweep runs the same hygiene checks:
  - REF is measured at the same widths and stored as `ref-sweep.json`, kept with the locked REF.
  - `--fix` writes breakpoint-scoped CSS and verifies it by re-running the sweep, then appends it to
    `verified-patch.css`.
- Selftest v11 H (neutral fixtures `hygiene-*.html`):
  - defects detected;
  - the verified patch makes the gate PASS;
  - the same defect on REF is skipped.
  - Hygiene is also caught by the sweep.
  - Result: v11 31/31. imagediff, page and convert unchanged and passing.

## 11.6.0 — Rendering-quality gate, volatile-content masking, image sharpness

Ideas taken from established QA tools: Playwright's mask, Percy and BackstopJS stabilisation, the
Lighthouse image-size-responsive audit, axe colour-contrast (WCAG 2.x luminance), the canvas
font-availability test, and variance-of-Laplacian focus measures. Each is applied as a parity
check (DEV worse than REF), not as a standalone audit.

- New `quality` gate (`JS_QUALITY` captured on both sides, recomputed by the gatekeeper):
  - `font_fallback`: the first family of `font-family` is unavailable (canvas test against three
    generic baselines, with a Vietnamese diacritics sample), or its FontFace failed to load.
  - `image_low_res`: shown at more than ×1.25 of its pixels; `object-fit: cover` crops count; same
    file / same scale on REF → not reported.
  - `image_distorted`: the aspect ratio is broken without object-fit.
  - `contrast`: below 4.5:1 or 3:1 while REF met it (resolved solid background; unknown over images).
  - Each finding comes with a manual action. Font loading comes first.
- `--mask` (section_parity and page_parity):
  - Volatile content is painted as one solid block on both sides, and its text is excluded from the DOM diff.
  - The capture gate fails when REF and DEV used different masks.
  - Videos are paused at frame 0.
  - page_parity now also passes `--hide` through.
- image_diff, `image_blurry`: for each region matched by SIFT, the focus measure (variance of the
  Laplacian, REF resized to the DEV size) is compared. DEV < 40% of REF → softer image. Findings
  inside a blurred region are demoted.
- Selftests (neutral fixtures):
  - v11 F (quality regressions detected, manual actions, same page passes) and G (volatile text
    fails without a mask, passes with `--mask`): 27/27.
  - imagediff `hero_image_blurry`: 9/9 layout cases.
  - page 7/7, convert 21/21.

## 11.5.0 — Region correspondence, browser-UI strip, "Main differences"

Problem: two full-window screenshots (REF: text column on the left and a large illustration on the
right; DEV: text column centred and narrower, illustration at ~60% size) gave 43 findings, but the
main differences were missing or buried among medium/low rows, and the address bar / tab strip
created findings of their own.

- Arrangement layer, new general measurement `region_correspondence`. SIFT keypoints are matched
  REF↔DEV, grouped by RANSAC similarity transforms, and then split into spatially connected regions:
  - `region_scaled`: the same image or block at another size (×0.59).
  - `region_moved`: content moved sideways (+491px), with "DEV centres it, REF has it on the left".
  - It works on photos, illustrations and text alike, without block segmentation.
- Consequence handling:
  - Findings inside a resized or moved region are demoted (lines there are paired with the wrong partner).
  - A slight (≤15%) text scale stays a text finding.
  - An indent with the same offset wins over `region_moved`.
- Frame layer, `strip_browser_chrome`: strips the tab strip, toolbar and bookmarks (short grey
  stripes, identical except for the URL) and the scrollbar. A white band taller than a toolbar is
  treated as the page header and never cut.
- Report: a "Main differences" section (up to 6 high findings, largest area first); `main_differences`
  in the CLI output.
- Fixes (`section_parity` image mode):
  - `region_scaled` on media → width/max-width/height:auto from the REF size; on text → font-size.
  - `region_moved` → a manual arrangement action (span / offset / alignment / container), never margins.
- Selftest (neutral fixture `selftest/imagediff/hero.html`): `hero_moved_and_resized`,
  `browser_chrome_ignored` (same page, different URL → PASS) and `browser_chrome_real_diff`.
  All suites pass: imagediff 5/5 good, 29/29 bad, 18/18 corpus, 8/8 layout, fix loop; v11 22/22;
  page 7/7; convert 21/21.

## 11.4.0 — Layered comparison: arrangement layer, design-frame isolation

Problem: a REF design (3 columns in one row, rounded frame) and a DEV (2 columns + 1 wrapped below,
list indented, square frame) produced only noise: the screenshots had a canvas around the frame and
a different zoom, and nothing compared the ARRANGEMENT of blocks.

- General doctrine (docs/OVERVIEW.md §4, SKILL, rules): compare in layers — frame → arrangement →
  size/spacing → text → graphics/colour — and report the highest differing layer first. No
  component- or site-specific rules; a new escape is fixed by a general measurement for its layer.
- Frame layer: `isolate_artboard` strips a uniform canvas around a design frame (only for
  screenshots / design exports, never for element captures), measures corner radii
  (`container_radius`), and normalises any zoom (non-integer zoom tolerance included).
- Arrangement layer (`layout_findings`): text blocks and object blocks (images, icons, buttons,
  cards) matched by shape and glyph count (wrap-tolerant), position prior for look-alikes;
  `grid_columns` (blocks side by side in REF, stacked in DEV and the reverse, counted per row),
  `block_moved`, `indent` (within a block and relative to the block above). Lower-layer findings
  are demoted when a column dropped.
- Fixes: indent → padding-left/margin-left of the owning list or block, frame radius →
  border-radius + overflow, columns → manual action with spans. Verify loop: rules that lost on
  specificity are retried with `!important` instead of being quarantined; stale patches removed.
- Selftests: 5 neutral arrangement cases on two different page types (multi-column block on a
  design canvas, card grid): columns wrap, same layout at another zoom (must PASS), 4 → 3+1 cards,
  swapped cards, centred heading block; image-REF fix loop for the multi-column case.

## 11.3.0 — Whole-page loop with memory, hover states, responsive sweep

- `page_parity.py`: splits the REF page into bands, finds DEV sections (`clone-*` classes or
  bands), pairs them by order + text similarity (DP alignment) and reports MISSING / EXTRA
  sections; runs `section_parity.py` per pair; locks each REF capture on the first run;
  `loop-state.json` keeps every run, `page-report.md` shows the trend per section and flags
  STALLED sections (no improvement in 3 runs / same issues persisting) with the persistent
  issues to rebuild; whole-page certificate only when every section passes and none is missing.
- Hover states: every link / button is hovered on REF and DEV; colour, background, border,
  shadow, transform, underline and opacity on hover are compared; fixes are emitted as
  `selector:hover {…}` and verified by the injection loop (`--no-hover` to skip).
- Responsive sweep (`--sweep 1280,1024,768,414`): page overflow, elements outside the screen,
  overlapping text, clipped text, distorted images, tiny text, small tap targets at
  intermediate widths; stored as hashed evidence and re-checked by the gatekeeper.
- Visual findings already explained by a DOM issue at the same place are no longer repeated.
- Selftests: `run_selftest_v11.py` 22 checks (+hover, +responsive), new `run_selftest_page.py`
  7 checks (pairing, missing section, stall detection, page-level detect → fix → re-detect).

## 11.2.0 — Perceptual image comparison (visible differences no longer slip through)

Problem: many REF/DEV screenshot pairs differed visibly but passed. The image gate was a
pixel-percentage test (2% of pixels / 600px regions / colour threshold 40 allowed in image mode),
blind to faint decorations, justified-vs-left text, 1-2px larger numbers, lighter weights,
block shifts that turned everything red, crop contamination and background tone.

- New `visual-qa-autofix/scripts/image_diff.py` (also usable standalone on any two screenshots):
  scale normalisation, per-band registration (a spacing change is reported once with its px
  delta), CIE Lab ΔE with ±2px shift tolerance, low-threshold edge comparison (missing / extra
  icons, borders, faint patterns), local SSIM, OCR-free text metrics (glyph height at half
  contrast, ink-mass body, renderer-bias-normalised ink mass for weight, core ink colour with
  per-line ring background, line count, paragraph alignment), repeated micro-shape detection,
  photo awareness, crop contamination, findings consolidated and ordered by repair priority.
- `section_parity.py`: the `visual` gate replaces the old raster gate; image findings are
  anchored to DEV elements; with a live REF only differences the DOM check did not explain are
  added; with `--ref-image` the new `ImageFixPlan` turns findings into verified CSS
  (font-size × measured scale, colour, weight, text-align, spacing deltas, backgrounds);
  `--ref-profile figma|screenshot`. Captures use grayscale anti-aliasing (`--disable-lcd-text`).
- `run_selftest_imagediff.py`: 29 subtle visible differences must FAIL (live + figma), 5
  invisible ones must PASS (design-export anti-aliasing, JPEG, ΔE 0.4 background, 1px shift),
  all 18 real false-PASS corpus screenshots must FAIL, and the image-REF fix loop must reduce
  the difference and find the padding fix.
- Known limit: in image-only mode a low-contrast border-radius change at the ±2px edge
  (white card on a light background) is not separable from resampling noise; same-browser
  captures and the DOM check (live REF) catch it.

## 11.1.0 — REF → Flatsome UX Builder converter + structural linter

Problem: agents converting a site / screenshot into Flatsome still wrote raw `<div>`s,
wrong or nested `[section]`s, and hand-built cards instead of Icon Box / Image Box.

- `flatsome-architect/scripts/ref_to_flatsome.py`
  - `analyze`: reads the live REF at desktop + mobile (+tablet), classifies patterns and emits
    native shortcode: one `[section]` per full-width band (`--split-sections`), `[row]`/`[col]`
    spans incl. `span__sm`/`span__md`, row style from the gutter, wrapping grids as one row,
    `row_inner`/`col_inner` nesting, card box → column `bg_color/bg_radius/depth/padding`,
    `[featured_box]` (icon top/left/center, icon background), `[ux_image_box]`
    (bottom/overlay/vertical, image_height ratio, text padding, depth), `[button]`
    (outline/link, radius, padding, letter case), `[ux_stack]`, `[ux_banner]` + `[text_box]`
    for copy over images, `[ux_image]`, `[divider]`, `[accordion]` (`<details>`, aria),
    `[tabgroup]`, `[ux_slider]`, `[follow]`, `[contact-form-7]`, `[ux_video]`, dynamic
    `[blog_posts]` / `[ux_products]` for post/product lists. Attributes verified against the
    installed Flatsome 3.20.11 source.
  - `emit`: blueprint.json → shortcode (the screenshot/Figma path: agent writes the blueprint).
  - `assets`: `{{asset:key}}` placeholders → media IDs (inline SVG needs IDs) or REF URLs.
- `flatsome-architect/scripts/lint_ux_builder.py` (replaces `lint_flatsome_builder_v90.py`):
  tree-parsing linter — raw HTML, `[ux_html]` without documented exception, nested sections,
  section-per-item, row/col nesting names, non-col in row, link-as-button, CTA text links,
  hand-built image+heading cards, inline styles, unclosed tags, and `--blueprint` count
  conformance (missing featured_box / image_box / button ⇒ FAIL).
- `references/37-ref-to-ux-conversion.md` + `blueprint-screenshot-example.json`:
  recognition table, section segmentation rules, blueprint schema.
- `run_selftest_convert.py`: 21 checks (pattern recognition, lint catches, blueprint mismatch).
- Rules `flatsome-zero-raw-div.md`, `flatsome-native-first.md`, `clone-orchestrator` updated
  to make the converter + linter mandatory.

## 11.0.0 — Section Parity Engine (detect → verified fix → certified PASS)

Root causes fixed:

- **Not detecting differences**
  - Node/Playwright scripts could not run without `npm i playwright` in the plugin folder →
    agents fell back to eyeballing. New engine is Python and uses bundled Chromium or the
    system Chrome/Edge.
  - Gatekeeper trusted hand-written gate JSON; most required gates had no producer.
    New gatekeeper recomputes every gate from SHA-256-locked evidence and rejects forged,
    edited, preview (injected CSS) or single-breakpoint results.
  - `differential_auditor.py` was hard-wired to one counter section (`heading`, `numbersSample`)
    and returned PASS (0 == 0) for any other section → removed.
  - Pixel threshold 0.1 hid colour / weight / 1–2px errors → replaced by property-level
    comparison (±2px geometry, ±0.5px font-size, ΔE ≤ 3) + shift-tolerant raster.
  - Missing REF elements were never reported; typography in contracts was captured but not
    compared; section snapshots were page-wide → all fixed in the engine.
  - Fixed/sticky overlays, lazy-load, sliders and reveal animations are now neutralised in code.
  - Stop-gate no longer accepts `session.json status: PASS` without a certificate; hooks enabled.
- **Detecting but not fixing**
  - Differences are now named by DOM node + CSS property + REF/DEV values + DEV selector +
    Flatsome owner.
  - padding / margin / gap / width / height now get fixes (local-gap and inset analysis on
    visible nodes only, never on invisible framework wrappers).
  - `--fix` injects candidate CSS into DEV, re-measures, escalates `!important` only when not
    applied, reverts harmful batches, prunes non-contributing rules, collapses repeated items
    and wraps rules in Flatsome breakpoints → `verified-patch.css`.
  - Structure-first is enforced in code: spacing fixes below a missing/extra/changed element are deferred.

Added: `section_parity.py`, `run_selftest_v11.py`, `selftest/v11/*`. Rewritten: `gatekeeper.py`,
`visual-qa-autofix/SKILL.md`, `rules/qa-autofix.md`, QA agents. Legacy v8–v10 scripts kept as
diagnostics only.

## 10.3.0 — Self-Contained Flatsome Mastery Skill, Sequential Product Flow & Elastic Pattern Scaling Doctrine

- **Integrated Flatsome Mastery Skill**: Included comprehensive `flatsome` guide and cheatsheet directly inside plugin skills (`skills/flatsome/`), covering theme actions, filters, UX Builder CPT registration, and child theme starter.
- **Product Details Sequential Layout Architecture**: Formalized the decoupling pattern to convert WooCommerce product tabs into sequential vertical content flows using standard WooCommerce hooks.
- **Responsive Elasticity for Patterned Heading Backgrounds**: Standardized fluid background scaling doctrine to eliminate edge cutoffs on decorative heading banners when containers exceed raw asset dimensions.
- **Header Navigation Dropdown Isolation**: Formalized scoped list-item margin normalization within navigation containers to prevent sub-menu gutter shifts without leaking into page content.
- **Semantic Hygiene for Supplemental Page Construction**: Mandated native Flatsome grid elements and theme typography for missing pages, prohibiting generic AI design clichés (unilateral borders, nested pastel cards, emojis).
- **Expanded Case Registry**:
  - `pattern-background-heading-discontinuity`
  - `product-tabs-to-sequential-content-flow`

## 10.2.0 — Content Isolation, Mega-Menu Gutter Fix & Archive Hook Suppression Doctrine


- **Flatsome Archive Hook Suppression**: Standardized suppression of Flatsome's default duplicate title strip (`flatsome_category_title` / `shop-page-title category-page-title page-title`) and breadcrumbs via `woocommerce_before_shop_loop` or action removal when custom headers or global breadcrumbs are active.
- **Mega-Menu Design Granularity & Negative Gutter Elimination**:
  - Prohibited blanket assignment of `_menu_item_design = 'full-width'`. Assigned full-width only to multi-column mega menus; maintained `default`/vertical for single-list menus.
  - Eliminated Flatsome's nested `ul.nav-dropdown > li` negative margin gutters preventing column indentation shifting ("thò thụt").
- **WordPress KSES & Content Hygiene Doctrine**:
  - Enforced ZERO `<script>` tags in `post_content` and UX Blocks to prevent WordPress KSES filter stripping and raw JavaScript plain-text leakage onto the frontend.
  - Enforced stripping static Table of Contents (`<table id="muc-luc">` or `#toc_container`) during crawl/import, relying strictly on client-side dynamic TOC generation.
- **Accordion Event Collision & Jitter Fix**: Eliminated animation jank/stutter by removing duplicate jQuery click handlers on `.accordion-title` and removing CSS height transitions on animated containers.
- **Slider Navigation Arrow SVG Primitive Verification**: Mandated verification of slider arrow SVG paths and styling (distinguishing custom vector assets from default theme triangles).
- **Clickable Side-by-Side Visual Proof Mandate**: Mandated outputting clickable markdown links for all section audit pairs (REF vs DEV vs Side-by-Side compare on both Desktop and Mobile).
- **Expanded Case Registry**: Added 7 generic failure patterns to `case-registry.json`:
  - `archive-duplicate-header-collision`
  - `embedded-script-kses-leak`
  - `static-toc-database-contamination`
  - `slider-navigation-arrow-primitive-mismatch`
  - `accordion-toggle-event-collision-jitter`
  - `mega-menu-design-blanket-assignment`
  - `single-product-container-overflow-or-unwanted-dividers`
- **New Generic References**:
  - `skills/flatsome-architect/references/33-archive-header-and-breadcrumb-suppression.md`
  - `skills/flatsome-architect/references/34-header-megamenu-and-nav-fidelity.md`
  - `skills/flatsome-architect/references/35-content-safety-and-script-isolation.md`

## 10.1.0 — In-Browser CSS Extraction, Compounded Spacing & Slider Lifecycle Doctrine

- **In-Browser CSS-Used Extraction Engine**: Added recursive stylesheet walker matching selectors, pseudo-elements (`:hover`, `::before`, `::after`), `@media`, and `@supports` directly in the live browser context.
- **Dynamic Viewport Settling**: Mandated scroll-into-view and hydration pauses (500–1000ms) for IntersectionObserver and Flickity carousels before DOM extraction and visual QA capture.
- **Compounded Spacing Prevention Doctrine**: Formalized the flat content model rule (`[section padding="0px"]` + calibrated `[gap]` elements) preventing vertical gap ballooning.
- **Flatsome Slider Shortcode Quirks**:
  - Documented inverted `hide_nav="true"` parameter in `[ux_slider]` (activates `.slider-show-nav` for permanently visible arrows).
  - Documented `[ux_products type="slider"]` navigation syntax (`class="slider-show-nav" slider_nav_position="outside"`).
  - Enforced query count integrity (`products="N"` matching visible columns x rows).
- **E-Commerce Card & Brand Styling Patterns**: Added rules for zero border-radius on technical watch cards and clean grayscale-to-color transition on logo links without double border-radius.
- **Expanded Case Registry**: Added 4 new failure patterns: `compounded-section-spacing`, `below-fold-lazy-slider-uninitialized`, `inverted-slider-nav-parameter`, and `image-filter-state-transition`.
- **New References**:
  - `skills/clone-evidence-engine/references/11-css-used-extraction-engine.md`
  - `skills/flatsome-architect/references/31-slider-nav-and-spacing-doctrine.md`

## 10.0.0 — Evidence-Driven Clone Compiler


- Added `clone-evidence-engine` skill.
- Added immutable SHA-256 reference locks.
- Added machine-readable section contracts and contract coverage gate.
- Added live section contract capture with ARIA and CDP platform-font evidence.
- Added multi-width breakpoint topology probing.
- Added asset contact-sheet + hash manifest builder.
- Added interaction/state manifest schema.
- Added route/template matrix schema and global-component ownership guidance.
- Added contract comparator and advisory Flatsome plan suggester.
- Added `reference_integrity` + `evidence_contract` to every archetype gate set.
- Bound PASS certificates to the exact result hash and evidence identifiers.
- Added read-only reference analyst and dedicated Flatsome builder subagents.
- Added current-schema Antigravity PreToolUse safety guards.
- Added 80 audit loops (241–320).
- Retained V9 source-verified Flatsome architecture and V8.3 CSS Evidence Engine.

## 9.0.0 — Source-Verified Flatsome Architecture

- Added `flatsome-architect` as the master Flatsome architecture skill.
- Reframed Zero-DIV as Zero Raw-DIV authoring inside UX Builder.
- Added source-verified native shortcode catalog from supplied Flatsome 3.20.9.
- Corrected `[accordion_item]` → `[accordion-item]`.
- Corrected misuse of `[blog_posts posts="cpt-slug"]`; posts= is a count and default query is post.
- Added CPT/WooCommerce reusable-component architecture.
- Verified `.col` bottom padding, context-specific negative row margins, `.row:after` clearfix,
  1080px default row/container max-width, `.row-full-width`, fl-icons protection and Page - Full Width.
- Rejected blanket clearfix/mobile-row/Flickity resets.
- Rejected direct-DB writes as default workaround for KSES.
- Added accessibility caution for `display: contents`.
- Added calibrated 8 Hard Gates without weakening pixel-perfect PASS thresholds.
- Added Builder-content, scoped-CSS, mobile-overflow and typography audit helpers.
- Added 60 audit loops (181–240).
- Kept live-site CSS Evidence Engine and deterministic visual QA from V8.3.

## 8.3.0 — CSS Evidence Engine

- Integrated the useful section-level CSS extraction concept from CSS Used into live-site clone workflow.
- Added matched authored CSS + computed CSS + ancestor variables + pseudo-element + geometry evidence.
- Added semantic REF↔DEV element mapping.
- Added property-level CSS delta reporting.
- Added STRUCTURE_FIRST vs CSS_OK repair classification.
- Added scoped candidate CSS generation.
- Added Flatsome translation rules instead of blind source selector copying.
- Added responsive/state sweep requirements.
- Added audit loops 161–180.
- Preserved Antigravity schema compliance from 8.2.1.

## 8.2.1 — Antigravity schema compliance patch

- Removed unsupported `version` and `keywords` fields from `plugin.json`.
- Kept plugin version in standalone `VERSION`.
- Added valid `model_decision` frontmatter to every file in `rules/`.
- Revalidated custom-agent frontmatter against current official fields.
- Normalized plugin hook definitions and documented Stop/PreInvocation contracts.
- Added an automated package compliance validator.
- Added install/visibility guidance for custom plugins.

## 8.2.0 — 2026-09-24

### QA
- Re-audited capture determinism and screenshot environment rules.
- Added dense-window diff to prevent small local regressions being diluted by large pages.
- Added micro-component comparison guidance and executable synthetic regression tests.
- Added ARIA/state snapshot strategy for structural and interaction-state verification.
- Strengthened exact-dimension and exact-section capture requirements.
- Added detector-to-repair mapping and Flatsome-aware repair priorities.
- Added known-bad regression corpus runner for the supplied false-PASS examples.
- Added QA research/source notes and 50 additional audit loops.

### Flatsome
- Re-audited official UX Themes collection scope.
- Re-verified Blocks, Studio, Header/Mega Menu, responsive options, page templates,
  custom product layouts, custom CSS, custom fonts, CPT support and theme hooks.
- Re-generated metadata from supplied Flatsome 3.20.9 archive:
  86 UX Builder registrations, 106 runtime shortcode tags, 18 page templates.
- Added native-element decision matrix, extension/hook strategy, WooCommerce clone strategy,
  version-drift rules and QA→Flatsome repair mapping.

### Packaging
- Plugin manifest version bumped to 8.2.0.
- Main skills remain compact; deep knowledge remains progressively loaded.
