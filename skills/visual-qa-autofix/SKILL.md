---
name: visual-qa-autofix
description: Fail-closed visual QA and repair loop for cloning a section from a live site, Figma or screenshot into WordPress/Flatsome. Uses ONE deterministic engine (section_parity.py) that measures REF vs DEV with ±2px tolerance, names every difference by DOM node + CSS property, synthesises a CSS patch, verifies it by injection, and a gatekeeper that re-derives PASS from locked evidence.
---

# Visual QA Autofix v11

## Why v11 exists

v10 failed in two ways: (1) differences were not detected — the Node scripts did not run
without `npm i playwright`, gates were hand-written JSON, thresholds hid 1–2px / colour /
weight errors, missing REF elements were never reported; (2) differences were detected but
not fixed — output was pixel boxes with no DOM node, no CSS property, no Flatsome owner, and
padding/margin/gap never got a fix. v11 replaces all of that with one engine.

## Goal of the loop

```text
detect → fix → detect again → fix … until REF and DEV are visually indistinguishable
```

Not 100% pixel identical (fonts rasterise differently in Figma vs Chrome, sources differ),
but no difference a person can see: geometry within ±2px, font-size ±0.5px, colour ΔE ≤ 3,
same text / wrap / alignment / weight / images / icons / decorations / states, desktop AND mobile.

## Whole page first (v11.3)

For a page, drive the loop with `page_parity.py`; it runs everything below per section:

```powershell
python "$VQA\page_parity.py" --ref-url "https://ref.com/" --ref-root "main" --dev-url "http://site.local/" --out ".visual-clone\qa\home" [--fix]
```

- REF is split into full-width bands; DEV sections are found by their `clone-*` class
  (converter output) or by bands of `--dev-root`. Pairs are validated by text similarity:
  **MISSING SECTION / EXTRA SECTION** are reported first.
- REF of every section is captured once and **locked** (`_ref-lock/`); `--refresh-ref` only
  when the reference itself changed.
- `loop-state.json` remembers every run: `page-report.md` shows the trend per section
  (e.g. `37 → 12 → 3`). A section whose issues stop falling for 3 runs is **STALLED**: apply
  the verified patch if you have not; if you did and the same issues persist, rebuild that
  element natively — do not keep stacking CSS.
- `--only N` re-runs one section; the page is certified only when every section passes and
  no section is missing.

## The only tools you use for parity

```text
scripts/page_parity.py      whole-page loop with memory (sections paired, REF locked, stall detection)
scripts/section_parity.py   measure + diagnose + (optional) verified fix   (DOM + image, the main loop)
scripts/image_diff.py       perceptual comparison of ANY two screenshots   (used inside section_parity too)
scripts/gatekeeper.py       certificate, recomputed from evidence
scripts/css_used.py         CSS-Used + CDP cascade & !important conflict detector + CSS-Used-ChromeExt AST bundle + convUrlToAbs
scripts/real_browser_bridge.py  Real Google Chrome (channel='chrome') + real-browser-mcp A11y Snapshot + CSS-Used extension bridge
scripts/run_selftest_v11.py        DOM engine + hover + responsive sweep + cascade conflicts + 10-band + a11y + fix loop (35 checks)
scripts/run_selftest_page.py       whole page: pairing, missing section, stall detection, page-level fix loop (7 checks)
scripts/run_selftest_imagediff.py  image engine: 29 subtle visible differences must FAIL, 5 invisible ones
                                   must PASS, 18 real false-PASS screenshots must FAIL, image-REF fix loop
```

### Layered comparison (general doctrine — applies to every site)

Every site is different, so there are no rules for "footers", "menus" or "cards". Every comparison
goes through the same layers and the HIGHEST differing layer is reported and fixed first; lower
layers are usually its consequences (see `docs/OVERVIEW.md` §4):

1. frame — right region, same scale (canvas around a design frame and browser UI — tab strip, address
   bar, bookmarks, scrollbar — are stripped, zoom normalised)
2. arrangement — which blocks exist, how many sit side by side in a row, order, block alignment,
   indent relative to the block above (`grid_columns`, `block_moved`, `indent`), and where each part of REF
   went in DEV: SIFT keypoints + RANSAC similarity transforms give `region_scaled` (same image / block at
   another size, e.g. ×0.59) and `region_moved` (column moved +491px, centred instead of left)
3. size & spacing — 4. text — 5. graphics & colour

A block is any group of content (heading + lines under it, image, icon, button, card), matched
REF↔DEV by shape (line count, relative line widths, glyph count, aspect), not by position.
When a new kind of difference slips through, place it in a layer and add a GENERAL measurement
for that layer plus a neutral selftest case — never a site- or component-specific rule.

Read **Main differences** at the top of `image-diff.md` (also `main_differences` in the CLI output)
first: the biggest visible changes, largest area first. Fix them before anything else.

### How two images are compared (image_diff.py)

A pixel-percentage score misses what people notice. The visual gate combines:

| Technique | Catches |
|---|---|
| feature correspondence (SIFT + RANSAC, spatially grouped) | content shown at another size (`region_scaled`: fix → image width / font-size) or moved sideways (`region_moved`: fix → column span / offset / alignment in UX Builder, never margins) |
| focus measure (variance of Laplacian on matched regions) | an image shown softer than in REF (`image_blurry`: upscaled thumbnail, wrong WordPress image size, filter, heavy compression) |
| look-in-place veto | a text / position finding that comes from pairing (look-alike headings, JPEG noise) is dropped when REF and DEV show no pixel or edge difference at that very place |
| soft tone (blurred dE + repetition) | shadows, overlays, opacity, gradients, thin border colour, corner radius on repeated items - survives JPEG noise |
| spatial consequence rule | a layout change demotes only findings IN its rows (shape/wrap) or position findings BELOW it; independent defects elsewhere stay medium/high |
| browser-UI strip | full-window screenshots: a different URL / tab title is not a difference; the page header is never cut |
| scale normalisation | Figma @2x/@3x exports, wrong capture width |
| band registration (each content band aligned separately) | one spacing change reported ONCE with its delta (`spacing`: "DEV needs +20px above this block") instead of everything below turning red; sticky header / next section leaking into the crop (`crop_contamination`, `block_missing`) |
| perceptual colour (CIE Lab ΔE, ±2px shift tolerant) | fills, tones, backgrounds (`color_fill`, `background_tone`) |
| edges (low-threshold Canny + distance transform) | missing / extra icons, borders, faint patterns and decorations (`missing_detail`, `extra_detail`, `background_pattern`) |
| local SSIM | structural change inside an area (`shape_or_content`) |
| text metrics, no OCR: glyph height at half contrast, ink-mass profile, ink mass per width (renderer-bias normalised), core ink colour, line count, paragraph edges | `text_size`, `text_weight`, `text_color`, `text_width` (letter-spacing/family), `line_wrap`, `text_align` (justify / left / center / right), `text_missing` / `text_extra` |
| repeated micro shapes | border-radius / small icon / bullet differences repeated across cards |
| photo awareness (DEV DOM) | resampling of photos is ignored; a different image or crop is `image_differs` |

Text is judged by metrics, not pixels, so anti-aliasing differences between a design export
and Chrome do not create false failures. Captures use grayscale anti-aliasing
(`--disable-lcd-text`) so Windows ClearType fringes never look like colour differences.

Standalone (two screenshots, e.g. to triage a reported difference):

```powershell
python "$VQA\image_diff.py" --ref ref.png --dev dev.png --out .visual-clone\qa\triage --profile figma
```

Profiles: `live` (same browser, strict), `figma` (design export), `screenshot` (phone / JPEG).
Findings are ordered by repair priority (crop → spacing → missing blocks → graphics → text →
colour) and repeats are merged ("at 4 places"). A standalone image_diff never certifies PASS:
the certificate needs `section_parity.py` (use `--ref-image` for Figma) + `gatekeeper.py`.

Requirements: `python -m pip install playwright opencv-python numpy pillow`. The engine uses
the bundled Playwright Chromium if installed, else the system Chrome / Edge automatically.
If no browser can start, the report says `BLOCKED` — never fall back to eyeballing.

`$VQA` below = `%USERPROFILE%\.gemini\config\plugins\visual-clone-suite\skills\visual-qa-autofix\scripts`
(PowerShell: `$VQA="$env:USERPROFILE\.gemini\config\plugins\visual-clone-suite\skills\visual-qa-autofix\scripts"`).

## Step 0 — selectors (do this once per section)

- **REF selector**: the outer element of the section on the reference page (`#features`,
  `section:nth-of-type(3)`, `.elementor-element-3f2a`…). Verify it exists at 1440 and 375.
- **DEV selector**: give the Flatsome section a stable class in UX Builder
  (Section → Advanced → Class, e.g. `clone-features`) and use `.clone-features`.
  Never use `#section_123456` — Flatsome regenerates those ids; the engine warns if you do.

## Step 1 — measure

```powershell
python "$VQA\section_parity.py" `
  --ref-url "https://ref-site.com/page/" --ref-selector "#features" `
  --dev-url "http://site.local/page/"    --dev-selector ".clone-features" `
  --out ".visual-clone\qa\features"
```

- default viewports `1440x900,375x812` (add `768x1024` when REF has a tablet layout);
- tolerance: geometry ±2px, font-size ±0.5px, colour ΔE ≤ 3, raster tolerant to ±2px shifts;
- `.local` / `.test` DEV hosts with self-signed HTTPS are accepted;
- fixed/sticky headers, chat widgets, lazy-load, Flickity/Slick/Swiper, reveal animations
  are neutralised identically on both sides; extra overlays: `--hide ".chat-widget,.floating-cta"`;
- interaction states (open accordion, active tab): `--actions states.json` with
  `{"ref":[{"type":"click","selector":"..."}],"dev":[...]}`;
- **hover** is compared automatically for every link / button (colour, background, border,
  shadow, transform, underline, opacity); fixes come out as `selector:hover {…}` and are
  verified like any other rule (`--no-hover` to skip);
- **responsive sweep**: DEV is also checked at `--sweep 1280,1024,768,414` for page overflow,
  elements outside the screen, overlapping text, clipped text, distorted images (`object-fit:
  fill`), tiny text and small tap targets. Intermediate widths are where clones usually break;
  a high sweep issue fails the section;
- Figma / screenshot reference: `--ref-image hero-1440.png,hero-375.png` (one per viewport;
  @2x/@3x exports are scaled down automatically; `--ref-profile screenshot` for phone/JPEG
  captures). Every image finding is anchored to the DEV element under it, and `--fix` turns
  measured findings into CSS (font-size × measured scale, text colour, font-weight,
  text-align, gap/padding deltas, background colours) verified by injection. REF CSS is not
  readable in this mode — graphics, decorations and wrap differences stay manual actions;
- **volatile content** (date, time, counter, random testimonial, live price, autoplay slider
  that never stops on the same slide): `--mask ".live-date,.counter"`. The element is painted as
  one solid block on BOTH sides and its text is ignored; its box and the layout around it are still
  compared. REF and DEV must be captured with the same mask list (the capture gate checks it).
  Videos are paused on their first frame automatically; animated GIFs → mask them;
- **rendering quality gate** (`quality`, live and image mode, on DEV): font fallback (first
  family of `font-family` not available → the browser draws another font; canvas width test,
  Vietnamese sample, FontFace load errors), image upscaled > ×1.25 (blurry), image stretched
  (aspect broken without object-fit), text contrast below WCAG 4.5:1 / 3:1 where REF was fine.
  With a live REF only regressions vs REF count (parity, not an accessibility audit); fix the
  font loading BEFORE tuning sizes — every size measured with a fallback font is wrong;
- **UX hygiene gate** (`ux_hygiene`, every viewport, fixed automatically by `--fix`): text touching the
  screen edge, text jammed against the edge of its own box (pill, button, badge), a rounded / bordered
  box cut by the screen edge, one word alone on the last line, justified text in a narrow column,
  tiny or cramped body text. These are wrong on any site; they are skipped only when REF has the same
  defect on the same text (intended, rare), and a value measured on REF always wins. Rules and the
  manual UX checklist: `references/ux-ui-baseline.md`;
- **CSS evidence (CSS-used, read in the browser, not only screenshots)**: for REF and DEV the engine
  extracts every authored rule that styles the section (all stylesheets incl. cross-origin/CDN, `@media`,
  `@supports`, `@layer`, `:hover`, `::before`, inherited rules from body/`:root`, used `--vars`,
  `@font-face`, `@keyframes`) -> `ref-css-used-<w>.css` / `dev-css-used-<w>.css`. Every property
  difference in `parity-report.md` -> "CSS evidence" shows the WINNING rule on REF and on DEV (cascade:
  !important, layers, specificity, order, inline). Fix at the source: if the DEV rule is a theme / plugin
  / UX Builder value, change that setting instead of stacking overrides; reuse REF's authored value (%,
  em, clamp, media query) when it does not depend on REF's markup. The verified patch carries a
  `/* REF: selector { value } */` note on each declaration. It also automatically runs `detect_cascade_conflicts` (`important_clobbers_responsive`, `escaped_pseudo_content_leak`, `duplicate_important_collision`) and supports `--real-chrome` (`channel='chrome'`), `--cdp` (`CSS.getMatchedStylesForNode`), and `--bundle` (`vendor/css-used-ext/content.js`). Standalone:
  `python "$VQA\css_used.py" --url <url> --selector <sel> --width 1440 --out x.css [--real-chrome] [--cdp] [--bundle]`;
- after the first run, lock REF: reuse it with `--ref-from ".visual-clone\qa\features"` so
  the reference cannot drift while you repair (copy the `ref-*` files to a separate
  `.visual-clone\reference\features` folder first if you will overwrite `--out`).

Outputs in `--out`: `parity-report.md` (read this), `parity-report.json`, `ref-*/dev-*.png`,
`compare-<w>.png` (REF | DEV | diff, issues boxed), `diff-<w>.png`.

## Step 2 — read the report, in this order

1. **capture_integrity** FAIL → fix the capture (broken DEV images, horizontal overflow,
   fonts not loaded). Nothing else is trustworthy until this passes.
2. **Manual / structural actions** (`MISSING`, `EXTRA`, `TEXT CONTENT`, `WRONG IMAGE`,
   `ICON SHAPE`, `aria-*` state). These are markup/content, not CSS. Do them in UX Builder
   with native Flatsome elements. The engine deliberately defers spacing fixes below a
   structural issue — they will change once structure is right.
3. **typography / paint / geometry** issues: each row gives element, property, REF value,
   DEV value and the DEV selector. `candidate_fixes` in the JSON gives the declaration and
   the Flatsome owner element (`[section]`, `[col]`, `[ux_image]`…).
4. **visual** issues (gate `visual`, from image_diff): what a person would see that the DOM
   comparison did not explain — missing decorations/patterns, wrap/alignment, crop problems.
   Each has a box, a DEV element and a fix hint. A `visual` FAIL is a real FAIL.

## Step 3 — let the engine write and verify the CSS

```powershell
python "$VQA\section_parity.py" ...same args... --fix
```

`--fix` builds declarations from the measured REF values, injects them into the DEV page,
re-measures, escalates to `!important` only when the browser did not apply a value, reverts
batches that make things worse, prunes rules that do not contribute, and collapses repeated
items into one selector. Result: `verified-patch.css` + before/after numbers in the report.

Apply it like this:

1. Items listed under **Prefer UX Builder settings** (section padding, col padding, gap
   height, banner height…): set them on the Flatsome element instead of CSS.
2. The remaining CSS goes into the child theme `style.css` (or Flatsome → Advanced → Custom
   CSS), unchanged — it is already scoped to the section class and wrapped in Flatsome
   breakpoints (`max-width:549px` / `550–849px` / `min-width:850px`).
3. Never edit the parent theme, never paste REF stylesheets wholesale.

`--apply-css file.css` previews your own CSS without saving it. Preview runs can never
certify PASS.

## Step 4 — final measurement and certificate

Run Step 1 again **without** `--fix` / `--apply-css`. Repeat Steps 2–4 until every viewport
is PASS. Then:

```powershell
python "$VQA\gatekeeper.py" --reports ".visual-clone\qa" --out ".visual-clone\qa"
```

The gatekeeper accepts only engine-written reports, checks SHA-256 of every artifact,
recomputes every gate from the saved snapshots, requires desktop + mobile, and rejects any
measurement made with injected CSS. It writes `qa-pass-certificate.json` (what the stop hook
checks) or `qa-fail-certificate.json`.

## Hard rules

- PASS exists only as `qa-pass-certificate.json` from `gatekeeper.py`. Never write gate
  JSON, certificates or "PASS" verdicts yourself; never conclude parity from looking at images.
  If you or the user see a difference the tools did not report, run `image_diff.py` on the two
  screenshots and add the pair to `selftest/known-bad-corpus` (REF right, DEV left) so it stays caught.
- Never edit files in an `--out` evidence folder, never re-capture REF to make DEV pass,
  never widen `--tol` / `--font-tol` to finish.
- Structure before CSS. If a property keeps coming back after two `--fix` rounds, the
  markup/element choice is wrong — rebuild that element natively.
- Report to the user with clickable files: `parity-report.md`, `compare-1440.png`,
  `compare-375.png`, and before/after issue counts.
- `BLOCKED` is legitimate only for: REF unreachable / bot challenge (use `--ref-image`),
  selector not present at a required viewport, no browser. State the exact reason.

## Loop

```text
measure → structure actions → --fix → apply (UX Builder attrs first, then CSS) →
final measure → repeat until PASS → gatekeeper → done
```

Stop only on gatekeeper PASS, genuine BLOCKED, or explicit user abort.

## Legacy tools (diagnostics only, never for PASS)

`compare_visual_v82.py`, `semantic_compare.py`, `compare_layout_graph.py`, `*.mjs` capture
scripts (need `npm i playwright` in the plugin folder), `repair_planner_v82.py`,
`autofix_controller.py`, and `config/archetype-required-gates.json` remain for reference.
The archetype checklists (`references/archetype-gates.md`) are still a good review aid, but
their gates are covered by the engine's structure/geometry/typography/paint/state gates.
