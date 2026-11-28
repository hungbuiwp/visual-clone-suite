---
name: flatsome
description: >-
  Comprehensive guide and cheatsheet for developing, customizing, debugging, and cloning WordPress websites built with the Flatsome theme and UX Builder. Activate this skill whenever the user works with Flatsome, UX Builder, WooCommerce Flatsome layouts, child themes, theme hooks and filters, or when cloning/migrating a Flatsome website.
---

# Flatsome Theme & UX Builder Mastery Guide

Flatsome is an ultra-fast, responsive WooCommerce WordPress theme built by UX-Themes. It features a proprietary visual builder (**UX Builder**), a modular block template system (**UX Blocks**), Kirki-powered theme options, and custom AJAX Pjax navigation.

This skill equips you with production-grade workflows for development, customization, troubleshooting, and site cloning/migration.

---

## 1. Quick Workflow Map

| Task | Primary Resource & Workflow |
| :--- | :--- |
| **Cloning or Migrating a Flatsome Site** | Read [references/clone-and-migration.md](references/clone-and-migration.md) — Follow strict serialized search & replace rules, theme mods alignment, and cache flushing. |
| **UX Builder Custom Elements & CPTs** | Read [references/ux-builder.md](references/ux-builder.md) — Enable UX Builder on CPTs, register custom elements, or modify built-in elements. |
| **Theme Hooks & Filters (67 Actions & 67 Filters)**| Read [references/hooks-and-filters.md](references/hooks-and-filters.md) — Inject code into header, footer, product cards, or filter Pjax and queries. |
| **WooCommerce Single Product & Catalog Layouts** | Read [references/woocommerce-layouts.md](references/woocommerce-layouts.md) — Custom Product Layout shortcodes, swatch controls, and catalog mode. |
| **Code Snippets, Fonts, Pjax & Optimizations** | Read [references/snippets-and-tips.md](references/snippets-and-tips.md) — Ready-to-use snippets for Pjax, lightboxes, fonts, and caching. |
| **Troubleshooting (Infinite Spinner, WAF, Icons)** | Read [references/troubleshooting.md](references/troubleshooting.md) — Fix UX Builder loading issues, memory limits, and CORS icon bugs. |
| **Theme Codebase Architecture** | Read [references/architecture.md](references/architecture.md) — Directory structure, bootstrap order (`inc/init.php`), and core classes. |

---

## 2. Core Development Rules

### Rule 1: Always Use a Child Theme
Never modify the parent `flatsome/` files directly. Place all custom code in `flatsome-child/functions.php` and custom CSS in `flatsome-child/style.css` (starter template available at [examples/child-theme-starter/](examples/child-theme-starter/)).

### Rule 2: Preserve Serialized Data During Cloning
> [!CAUTION]
> Never run raw SQL `REPLACE()` queries on `wp_options` or `wp_postmeta`. Flatsome stores layout structures, `_ux_builder_data`, and `theme_mods_flatsome` as serialized PHP arrays. Always use WP-CLI (`wp search-replace --precise --recurse-objects`) or the *Better Search Replace* plugin.

### Rule 3: Prefer Slugs for UX Blocks
When referencing UX Blocks across pages, mega menus, or custom layouts, use the block slug `[block id="promo-banner"]` rather than numeric IDs `[block id="142"]`. Post IDs can shift during database imports, whereas slugs remain portable.

### Rule 4: CPT Single Templates Require `the_content()`
When enabling UX Builder on Custom Post Types with `add_ux_builder_post_type('cpt_slug')`, ensure the single template (`single-cpt_slug.php`) calls `the_content()`. UX Builder cannot mount or save content without this standard WordPress function.

---

## 3. Essential Cheat Codes

### Enable UX Builder on a Custom Post Type
```php
add_action( 'init', function () {
    if ( function_exists( 'add_ux_builder_post_type' ) ) {
        add_ux_builder_post_type( 'portfolio' );
    }
} );
```

### Dynamically Assign Custom Product Layout Block
```php
add_filter( 'flatsome_product_block', function ( $block, $product ) {
    if ( is_a( $product, 'WC_Product' ) && has_term( 'sneakers', 'product_cat', $product->get_id() ) ) {
        return 'sneakers-custom-layout'; // UX Block slug
    }
    return $block;
}, 10, 2 );
```

### Flush Theme Caches After Migrations
1. **Flatsome Transient Cache**: **Flatsome > Advanced > Maintenance > Clear Transient Cache**
2. **Kirki Dynamic CSS**: **Flatsome > Advanced > Maintenance > Regenerate Kirki Cache**
3. **Permalinks**: **Settings > Permalinks > Save Changes** twice.
