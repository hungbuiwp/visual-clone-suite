# Flatsome Slider Navigation, Lifecycle & Compounded Spacing Doctrine V10.1

This reference documents source-verified behaviors, shortcode parameter quirks, and layout anti-patterns discovered and resolved during real-world Flatsome live-site clone verification.

---

## 1. Compounded Spacing Antipattern (Flat Content vs Nested Sections)

### The Problem
Reference WordPress sites often use a flat content model directly inside `#content`. Sections are stacked sequentially, separated only by discrete spacing elements (e.g. `<div class="gap-element" style="padding-top: 20px;">`) or minimal heading margins.

When recreating these sections, developers frequently wrap each section in:
- `[section padding="30px"]` (adds 30px top + 30px bottom)
- plus `[gap height="25px"]`
- plus `h2 { margin-bottom: 15px; }`

This compounds vertical space to **70–90px**, causing severe vertical proportion distortion.

### The Doctrine
1. **Default to Zero Section Padding**: When cloning sections inside a continuous page body, set `[section padding="0px"]` or omit the outer `[section]` wrapper if background styling is not required.
2. **Explicit Gap Elements**: Use discrete `[gap height="XXpx"]` shortcodes that match the exact computed distance measured on the reference site.
3. **Reset Unwanted Heading Margins**: Check computed `margin-top` and `margin-bottom` on headings (`h2`, `h3`) within the section and calibrate them to the reference truth.

---

## 2. Flatsome Slider Quirks & Behavioral Lifecycle

### Quirk A: Inverted `hide_nav` Parameter in `[ux_slider]`
In Flatsome's core shortcode implementation (`inc/shortcodes/ux_slider.php`):

```php
if ( $hide_nav == 'true' ) {
    $classes[] = 'slider-show-nav';
}
```

- **Counter-Intuitive Result**: `hide_nav="true"` does **NOT** hide navigation controls. Instead, it explicitly attaches the `.slider-show-nav` CSS class, which makes navigation arrow buttons **permanently visible** on screen.
- **Hover-Only Behavior**: Leaving `hide_nav` unset or setting `hide_nav="false"` keeps arrow buttons hidden by default, revealing them only when hovering over `.has-hover`.
- **Implementation Rule**: Whenever the reference design requires permanently visible slider arrows (e.g. corporate client logos, partner carousels, testimonials), ALWAYS set `hide_nav="true"` on `[ux_slider]`.

### Quirk B: Navigation Controls in `[ux_products type="slider"]`
Unlike `[ux_slider]`, `[ux_products]` does not support the `hide_nav` attribute.

To configure persistent, outside-positioned arrows on product sliders:
- Add `class="slider-show-nav"` to force arrows to remain visible without hover.
- Set `slider_nav_style="simple"` or `slider_nav_style="circle"` for clean minimal arrows.
- Set `slider_nav_position="outside"` to push buttons outside the product grid boundary.

```text
[ux_products type="slider" class="slider-show-nav" slider_nav_style="simple" slider_nav_position="outside" products="16" columns="4"]
```

### Quirk C: Below-the-Fold Lazy-Hydration Lifecycle
Flatsome uses `IntersectionObserver` in `flatsome-slider.js` to defer Flickity slider initialization until elements scroll into or near the viewport.

- **The Pitfall**: Automated audit scripts or headless browsers capturing a full-page screenshot without scrolling will find uninitialized sliders:
  - Missing `.flickity-enabled` class.
  - Cells unmeasured and overlapping or stacked vertically.
  - Previous/Next button DOM nodes not yet injected.
- **The Mandatory Rule**: Any visual QA or audit script MUST scroll each target section into view and pause 500–1000ms for Flickity to hydrate and settle layout before capturing DOM or taking screenshots.

### Quirk D: Query Count Grid Integrity
When displaying multi-row product or post grids via shortcodes, `products="N"` must explicitly equal `columns * rows`.
- Example: A 4-column, 4-row grid requires `products="16"`.
- Flatsome's default query limit is 8; omitting `products` leaves the bottom half of the grid empty and fails layout geometry gates.

---

## 3. Brand & Card Micro-Interactions

### Watch / Technical E-Commerce Card Image Radius
Flatsome defaults to rounded corners on product card images in several shop styles. High-end watch, jewelry, and luxury e-commerce catalogs demand sharp geometric edges.
- Ensure product cards enforce:
  ```css
  .woocommerce .product-small .box-image img {
    border-radius: 0 !important;
  }
  ```

### Grayscale-to-Color Logo Transition Pattern
When building partner, brand, or client logo grids:
1. Use native `[row]` + `[col]` architecture for uniform grid alignment.
2. Prevent double border-radius: Do not apply background colors or border-radius to both `<a>` and `<img>`. Set `<a>` background to `transparent` with `padding: 0`.
3. Apply state transitions directly to the logo image:
   ```css
   .dt-brand-grid .ux-logo-image {
     filter: grayscale(1);
     opacity: 0.85;
     border-radius: 12px;
     transition: all 0.3s ease;
   }
   .dt-brand-grid .ux-logo:hover .ux-logo-image {
     filter: grayscale(0);
     opacity: 1;
     transform: scale(1.03);
   }
   ```
