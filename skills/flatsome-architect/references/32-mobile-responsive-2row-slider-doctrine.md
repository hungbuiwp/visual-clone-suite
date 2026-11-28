# Mobile Responsive 2-Row Flickity Slider Pattern (.xc-row-slider) V10.2

This reference documents the architectural doctrine and implementation rules for transforming native Flatsome multi-row grids into 2-row horizontal Flickity sliders on mobile viewports.

---

## 1. Architectural Motivation

In luxury e-commerce and brand catalogs (e.g. watch brands, certification logos, iconic collections), desktop screens display logos in a clean, multi-column grid across 2 rows (e.g. 6 columns x 2 rows = 12 items).

### The Antipattern to Avoid
- **Naive Mobile Responsive Columns**: Allowing native Flatsome columns to wrap down to 2 columns on mobile (`span__sm="6"`) stacks 12 items across 6 vertical rows, tripling section height and exhausting mobile user scroll attention.
- **Pure CSS Overflow Hack (`display: grid; grid-auto-flow: column;`)**: Fails on touch momentum, lacks edge snapping consistency, has no next/previous arrow navigation, and breaks if any script expects standard DOM hierarchy.
- **Raw DIV Custom Slider Authoring**: Breaks Flatsome UX Builder editability and violates the **Zero Raw-DIV authoring policy**.

### The Hybrid Solution
Keep the desktop markup **100% native Flatsome shortcode** (`[row_inner]` + `[col_inner]`), add a semantic marker class `xc-row-slider`, and progressively enhance it on mobile (<850px) into a 2-row Flickity carousel.

---

## 2. Shortcode Specification

In `post_content` or UX Builder:
```text
[row_inner style="small" col_spacing="small" class="dt-brand-grid xc-row-slider" v_align="middle" h_align="center"]
  [col_inner span="2" span__md="4" span__sm="6"]
    [logo hover="color" img="..." link="..." height="50"]
  [/col_inner]
  ...
[/row_inner]
```

- Zero raw `<div>` tags authored.
- Full UX Builder UI node tree remains editable by non-developers.
- Desktop renders as native 6-column grid across 2 rows.

---

## 3. Mathematical Pairing Formula for 2-Row Carousel

When total items $N$ are to be displayed across 2 rows in horizontal slide columns:

$$\text{ncol} = \lceil N / 2 \rceil$$

For each column index $i \in [0, \text{ncol} - 1]$:
- **Top Row Item**: item at index $i$
- **Bottom Row Item**: item at index $i + \text{ncol}$ (if present)

### Real-World Example ($N = 12$):
- $\text{ncol} = 6$
- Slide Column 0: Top = 0 (KOI), Bottom = 6 (SEIKO)
- Slide Column 1: Top = 1 (SAGA), Bottom = 7 (SOKOLOV)
- Slide Column 2: Top = 2 (CASIO), Bottom = 8 (G-SHOCK)
- Slide Column 3: Top = 3 (ORIENT), Bottom = 9 (BABY-G)
- Slide Column 4: Top = 4 (CITIZEN), Bottom = 10 (FOSSIL)
- Slide Column 5: Top = 5 (DW), Bottom = 11 (SRWATCH)

Each slide column contains a `<div class="col-wrapper">` containing these two paired `.col` elements.

---

## 4. Flatsome Flickity Lifecycle & Chunk-Loading Trap

Flatsome does **not** load the full Flickity JavaScript bundle on initial page load. Instead, it provides a lazy loader stub:
```text
Flatsome: Flickity is lazy loaded. Use 'lazyFlickity()' to instantiate and 'flatsome-flickity-ready' event to interact with Flickity instead.
```

### The Pitfall
Calling `jQuery(element).flickity(opts)` on initial document ready invokes Flatsome's stub function, which prints a warning and **does not initialize the slider**.

### The Proper Flatsome Lifecycle Call
1. Check `window.matchMedia("(max-width: 849px)").matches`.
2. Group the items into `.col-wrapper` nodes.
3. Attach listener for `'flatsome-flickity-ready'`.
4. Call `jQuery(element).lazyFlickity(opts)`:
   ```javascript
   $row.one('flatsome-flickity-ready', function () {
       $row.find('img').on('load', function () {
           if ($row.hasClass('flickity-enabled')) {
               $row.flickity('resize');
           }
       });
   });

   if (typeof $row.lazyFlickity === 'function') {
       $row.lazyFlickity(opts);
   } else if (typeof $row.flickity === 'function') {
       $row.flickity(opts);
   }
   ```
5. On `$(window).on('load')` and `$(window).on('resize')`, only call `$row.flickity('resize')` **if** `$row.hasClass('flickity-enabled')`.

---

## 5. Flatsome Core CSS Specificity Override

Flatsome core stylesheet contains an aggressive reset:
```css
.flickity-slider > div:not(.col) {
  width: 100% !important;
}
```
Because `.col-wrapper` is a `div` without the `.col` class, Flatsome forces each slide column to `100%` width, destroying the 2-column mobile layout.

### Mandatory High-Specificity Override
```css
@media (max-width: 849px) {
  body .xc-row-slider .col-wrapper,
  body .xc-row-slider .flickity-slider > .col-wrapper,
  body .xc-row-slider .flickity-slider > div.col-wrapper {
    width: 50% !important;
    max-width: 50% !important;
    flex: 0 0 50% !important;
    display: inline-flex !important;
    flex-direction: column !important;
    box-sizing: border-box !important;
    padding: 0 4px !important;
    vertical-align: top !important;
  }
}
```

---

## 6. QA Verification Gate

When auditing a 2-row mobile slider:
1. **Desktop Check (1280px)**: Ensure `.xc-row-slider` does NOT have `.flickity-enabled` and all items render in native multi-column rows.
2. **Mobile Check (375px)**: Ensure `.xc-row-slider` has `.flickity-enabled` with `.col-wrapper` elements having `width: 50%` and `left: 0%`, `50%`, `100%`.
3. **Interactive Navigation**: Ensure Next/Previous buttons are rendered outside and functional with SVG icon masking.
