---
name: flatsome-architect
description: Source-verified Flatsome/UX Builder architecture for cloning a live site, screenshot or Figma into WordPress. Converts REF into native UX Builder shortcode with a deterministic converter (Section per band, Row/Col spans, Icon Box, Image Box, Button, Banner+Text Box, Stack, Accordion, Tabs, Slider, blog_posts/ux_products) and a linter that rejects raw DIV, nested sections and hand-built cards; plus scoped CSS, WooCommerce/CPT patterns and QA handoff.
---

# Flatsome Architect v11

This skill defines architecture; project-specific measurements stay in the project.

## 0. Conversion pipeline (MANDATORY — do not hand-author structure)

Agents repeatedly produced raw `<div>` trees, a `[section]` per card, nested sections and
image+heading columns instead of Icon Box / Image Box. The element choice now lives in code:

```text
live REF    → scripts/ref_to_flatsome.py analyze   (blueprint.json + ux-builder.txt)
image/Figma → write blueprint.json (references/37-ref-to-ux-conversion.md) → ref_to_flatsome.py emit
→ upload assets → ref_to_flatsome.py assets (IDs)
→ scripts/lint_ux_builder.py --file ... --blueprint blueprint.json   (must PASS, 0 errors)
→ save to the page → lint the SAVED post_content again (wp post get ID --field=post_content)
→ visual-qa-autofix: section_parity.py → --fix → gatekeeper.py
```

Rules:

- Load `references/37-ref-to-ux-conversion.md` before any clone build. Its recognition table
  is the decision source for which native element represents which REF pattern.
- Change structure by editing `blueprint.json` and re-emitting, never by typing raw HTML.
- Icon + title + text → `[featured_box]`; photo card → `[ux_image_box]`; CTA → `[button]`;
  copy over image → `[ux_banner]` + `[text_box]`; inline group → `[ux_stack]`; card box →
  column `bg_color/bg_radius/depth/padding`; posts/products lists → `[blog_posts]` /
  `[ux_products]` (dynamic, never copied HTML).
- One `[section]` per full-width band, never nested; row inside col = `[row_inner]`.
- `[ux_html]` only with `<!-- vcs-exception: reason -->` (maps/third-party widgets).
- `scripts/run_selftest_convert.py` proves converter + linter work on this machine.

Detailed knowledge is loaded from `references/` only when needed.

## 1. Zero Raw-DIV authoring policy

"Zero-DIV" means:

```text
NO developer-authored raw <div> trees inside UX Builder shortcode content
```

It does **not** mean the rendered DOM contains no `<div>` elements. Native Flatsome
shortcodes such as Row, Column, Image Box, Menu and Featured Box generate their own DIVs.

Goal:

- keep the UX Builder node tree editable;
- prefer native elements with stable semantics;
- avoid opaque HTML blobs that admins cannot edit visually.

Raw HTML is allowed only when all suitable native architectures fail and the exception is
documented with a reason and QA evidence.

## 2. Native-first element map

Use the closest native structure whose generated DOM supports the reference:

```text
major full-width band        → Section
major grid                   → Row + Column
small flex-like group        → Stack
image + content card         → UX Image Box when its markup fits
icon + title/body            → Featured Box
positioned banner overlay    → Banner + Text Box
button                       → Button
vertical spacer              → Gap
tabs                         → Tabgroup + Tab
FAQ                          → Accordion + Accordion Item
reusable injected fragment   → UX Block
footer/menu link list        → UX Menu + UX Menu Link
WooCommerce products         → UX Products / native WooCommerce elements
contact / inquiry forms      → [contact-form-7] shortcode (zero raw <form> HTML)
site search / lookup         → [search style="flat"] / [search style="outline"]
video hero / background      → [ux_banner video_mp4="..." video_visibility="visible"]
inner grid compositions      → [row_inner] + [col_inner] (never raw div trees)
multi-row mobile carousel    → Native Row (xc-row-slider) + Progressive Flickity enhancement
mega-menu navigation         → Full-Width only for multi-column mega menus; Default/Vertical for single lists
```

Responsive modifiers convention:
Use native Flatsome breakpoint suffixes: `span="6" span__sm="12" span__md="6"`, `height="520px" height__sm="380px"`, `width="65" width__sm="90"`.
Default page template: Assign `_wp_page_template` = `'page-blank.php'` for full-width edge-to-edge UX Builder canvas.

Never select an element merely because its name sounds similar. Inspect its generated DOM.

## 3. Source priority

When sources conflict:

1. target site's installed Flatsome runtime/version;
2. rendered DOM + computed styles on target;
3. same-version theme source metadata;
4. current official UX Themes documentation;
5. this skill;
6. generic assumptions.

The bundled metadata is verified against the supplied Flatsome **3.20.9** archive.

## 4. Live clone workflow

For `a.com → a.local`:

```text
measure REF
→ CSS Evidence REF
→ asset/state inventory
→ choose Flatsome native architecture
→ implement
→ CSS Evidence DEV
→ semantic/property diff
→ STRUCTURE_FIRST fixes
→ residual scoped CSS
→ deterministic visual QA
→ repeat until PASS certificate
```

## 5. Figma clone workflow

For Figma:

```text
rendered frame/prototype
→ node geometry + styled text + asset inventory
→ Flatsome architecture
→ deterministic capture
→ semantic/topology/raster QA
→ repair loop
```

Rendered truth outranks speculative redesign.

## 6. CSS isolation

Additional CSS must be scoped to a page/section/component root.

Never write broad project CSS such as:

```css
h1 {}
.row {}
.col {}
.button {}
* { font-family: ... !important; }
```

without a project/component scope and explicit justification.

## 7. Root-cause rule

Do not use CSS to hide wrong data, wrong card count, wrong markup, wrong native element or
wrong parent topology.

Two failed high-confidence structural CSS attempts:

```text
stop patching CSS → rebuild architecture
```

## 8. Responsive rule

Mobile/tablet are intentional layouts, not desktop shrinkage.

- preserve logical/content order;
- use native responsive spans/settings first;
- use flex `order` only when semantics remain correct;
- `display: contents` is not a default reordering trick and requires accessibility review;
- horizontal overflow is a hard failure;
- UX baseline while building (QA gate `ux_hygiene` fails otherwise, see
  `visual-qa-autofix/references/ux-ui-baseline.md`): keep the 15px column gutter on mobile (no
  `row-collapse` / zero Col padding around text), give pills / badges / buttons real padding on the
  element that carries the background, keep rounded / bordered boxes off the screen edge, use
  `text-wrap: balance` on headings and `pretty` on paragraphs, no justified text in narrow columns,
  body text ≥ 14px and line-height ≥ 1.4, tap targets ≥ 44px; never a fixed banner / section
  height on mobile when its content can be taller (use `height__sm` auto / a min-height): content
  spilling into the next section (`spill` / `overlap`) is a high hygiene failure.

## 9. WordPress safety

- parent Flatsome files are read-only;
- persistent PHP goes in child theme or functionality plugin;
- custom CSS goes in theme Custom CSS or child theme stylesheet;
- use WordPress APIs/hooks rather than direct DB writes by default;
- CPT/commerce logic belongs in reusable code, not page-body loop snippets.

## 10. QA completion

A page is not complete because it "looks close".

Completion requires Visual Clone Suite's deterministic PASS certificate.


## V10 contract input

For critical clone work, architecture decisions should consume the section contract rather
than a screenshot alone.

Use:

```text
semantic inventory
+ topology
+ repeated items
+ assets
+ breakpoint behavior
+ CSS Evidence / Figma evidence
→ native Flatsome plan
```

The contract is evidence, not a code generator. Native DOM must still be inspected.

## Field-Learned Doctrine References
- `references/33-archive-header-and-breadcrumb-suppression.md`: Hook suppression for duplicate shop titles and breadcrumbs when custom headers are active.
- `references/34-header-megamenu-and-nav-fidelity.md`: Granular mega-menu item design, sub-menu negative gutter normalization, wide-nav borders.
- `references/35-content-safety-and-script-isolation.md`: Zero script tags in post_content/UX blocks, dynamic TOC vs static TOC sanitization, accordion jitter fix.
- `references/36-product-sequential-sections-and-pattern-scaling-doctrine.md`: WooCommerce tab decoupling to sequential inline flows, fluid background pattern scaling, and scoped dropdown margin isolation.
