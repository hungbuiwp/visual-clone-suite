# WooCommerce Single Product Flow, Elastic Pattern Scaling & Header Submenu Architecture

This reference outlines high-level architectural doctrines for WooCommerce single-product flow customization, fluid background pattern scaling, and header navigation dropdown isolation.

---

## 1. WooCommerce Tab Decoupling to Sequential Inline Sections

### The Architectural Problem
E-commerce designs frequently display product information (such as reviews, technical specifications, or custom attributes) sequentially stacked in a continuous vertical reading flow directly below the product description, rather than confining them inside switchable tab panels.

### Antipatterns to Avoid
- **CSS Tab Overrides**: Forcing hidden tab panels visible using `display: block !important` or clearing tab panel heights breaks WooCommerce/Flatsome active-tab tracking, produces duplicate heading anchors, and disrupts keyboard accessibility.
- **Script Hacking**: Injecting JavaScript to click or switch tabs programmatically creates layout shifts and visual flicker during page load.

### Native Architectural Pattern
Decouple tab registration from tab rendering using standard WooCommerce hooks in the child theme or a site plugin:

1. **Unregister the tab** from the tabbed container via the `woocommerce_product_tabs` filter:
```php
add_filter( 'woocommerce_product_tabs', function( $tabs ) {
    // Unset the tab so it is omitted from the tabbed interface
    unset( $tabs['reviews'] );
    return $tabs;
}, 98 );
```

2. **Re-attach the template part** to the single-product summary flow at the intended vertical sequence:
```php
// Render sequentially after single product summary (priority 15 sits between description and related products)
add_action( 'woocommerce_after_single_product_summary', function() {
    if ( comments_open() || get_comments_number() ) {
        comments_template();
    }
}, 15 );
```

This guarantees clean semantic markup, native form submission handling, and zero dependency on client-side script overrides.

---

## 2. Responsive Elasticity for Decorative Heading & Container Patterns

### The Architectural Problem
Commercial themes and custom child themes often feature decorative bitmap patterns or textured banner graphics behind section headings, tab headers, or widget titles. When containers adapt to responsive viewports or expand beyond the source image's native pixel dimensions, fixed-size backgrounds cut short before reaching container edges, creating visual discontinuities.

### Architectural Principle
- **Avoid Fixed Width Constraints**: Never lock decorative title containers to fixed pixel dimensions.
- **Ensure Fluid Background Scaling**: Apply elastic background coverage (`background-size: 100% 100%` for stretch patterns, or `cover` for continuous textures) and full width to decorative heading components:

```css
/* Ensure decorative pattern titles stretch edge-to-edge across responsive viewports */
.heading-pattern-banner,
.widget-title-pattern,
.custom-section-title {
    width: 100% !important;
    background-size: 100% 100% !important;
}
```

---

## 3. Header Dropdown & Submenu Margin Isolation

### The Architectural Problem
Theme core stylesheets or nested navigation rules can introduce negative margins, gutter compensation, or unintended list-item spacing within dropdown menus (`.nav-dropdown`). This can cause column misalignment, horizontal overflow, or ragged indentation when users hover over adjacent menu items.

### Architectural Principle
- **Strict Container Scoping**: Normalize list-item margins strictly within navigation containers.
- **Prevent Global Bleed**: Never write un-scoped `li { margin: 0; }` resets that could alter sidebar widgets, blog post content, or product lists.

```css
/* Normalize navigation dropdown item spacing without affecting page content */
#header .nav-dropdown li,
#header .sub-menu li {
    margin: 0 !important;
}
```

---

## 4. Semantic Hygiene for Supplemental Page Construction

### The Architectural Problem
When creating supplemental pages (such as Contact, About, FAQ, or Terms) that lack a live reference or Figma comp, automated generation frequently introduces generic artificial layout tropes that clash with the site's design language.

### Core Guidelines
- **Prohibited Clichés**:
  - Heavy unilateral colored callout borders (`border-left: 4px solid ...`).
  - Arbitrary nested pastel background cards (`#f8f8f8`, `#fafafa`) inside existing grid columns.
  - Non-standard emoji icons in place of professional typographic hierarchy or theme icon sets.
- **Mandated Native Architecture**:
  - Build layouts using native Flatsome grid elements (`[row]` + `[col]`).
  - Utilize theme-native heading classes and typographic scales.
  - Embed form shortcodes (e.g. Contact Form 7) cleanly on the canvas without redundant card wrapping.
  - Align auxiliary content (such as responsive map embeds) proportionally with the content grid.

---

## 5. E-Commerce Catalog Initialization Hygiene

### The Architectural Problem
New WooCommerce installations often activate restrictive store holding modes (such as "Coming Soon" or private store features) by default. This causes catalog, archive, and single-product URLs to return holding pages for unauthenticated visitors during visual testing or QA crawls.

### Safeguard
Verify and ensure public catalog visibility during initial environment setup:
```bash
wp option update woocommerce_coming_soon "no"
wp option update woocommerce_store_pages_only "no"
```
