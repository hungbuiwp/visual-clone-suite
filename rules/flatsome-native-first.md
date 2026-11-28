---
trigger: model_decision
description: "Apply native-first Flatsome and UX Builder architecture rules whenever a task builds, clones, repairs, or reviews a WordPress site using Flatsome."
---

# Flatsome Native-First Rules 10.2

- Prefer the native element/composition whose generated DOM actually matches the reference.
- Section/Row/Column is the default major layout model, not a mandatory answer for every component.
- Use Stack for small linear groups, Banner/Text Box for positioned background compositions,
  UX Block for reusable/injected layouts, and WooCommerce/Product elements for commerce behavior.
- Do not use raw DIV trees when native elements model the component correctly.
- Do not force a native element whose wrappers/behavior make fidelity harder.
- Never layer default section padding on top of gap elements and heading margins; default to `[section padding="0px"]` when matching flat reference containers.
- Verify native shortcode parameter nuances:
  - In `[ux_slider]`, `hide_nav="true"` activates `.slider-show-nav` (forcing navigation arrows to remain persistently visible), whereas `hide_nav="false"` keeps them hover-only.
  - In `[ux_products type="slider"]`, use `class="slider-show-nav" slider_nav_style="simple" slider_nav_position="outside"` (or `circle`) for persistent outside arrows.
  - Ensure `products="N"` matches the visible matrix count (e.g., 4x4 = 16) rather than falling back to default 8.
- WooCommerce Archive Header Hook Suppression:
  - When custom page headers, hero banners, or global breadcrumbs are used on WooCommerce archive pages, suppress Flatsome's default duplicate title strip (`shop-page-title category-page-title page-title`) and breadcrumbs via action hooks (`flatsome_category_title`) and `woocommerce_show_page_title` to prevent redundant headers and compounded vertical spacing.
- Single Product Container & Action Conventions:
  - Enforce container bounds: Keep product summary, tabs/specifications, and related product carousels bounded within `.container`.
  - When a design calls for a direct action button without quantity adjustment, hide the quantity input (`.quantity { display: none !important; }`) and expand the Add-to-Cart button to 100% column width.
- Mega-Menu & Header Architecture:
  - Never blanket-assign `_menu_item_design = 'full-width'` across all menu items. Assign full-width only to multi-column mega menus; keep single-column link lists as `default` (vertical dropdown).
  - Reset Flatsome's native mega-menu negative margin gutters on `#wide-nav .nav-dropdown > .row` and `ul` to eliminate column indentation shifts ("thò thụt").
  - Calibrate breadcrumb padding to offset `#wide-nav` margin-bottom (e.g. 1%) for symmetric vertical spacing.
- Database Content Hygiene & Script Isolation:
  - Zero raw `<script>` tags inside `post_content` or UX Blocks. WordPress KSES sanitization silently strips script tags upon save, causing raw JavaScript/jQuery code to leak into frontend output as plain text. Always enqueue scripts in `functions.php` or `wp_footer`.
  - Strip static Table of Contents tables (`<table id="muc-luc">` or `#toc_container`) during the crawl/import pipeline. TOC must always be generated dynamically on the client side.
- Never edit parent Flatsome files.
- Persistent CSS/PHP belongs in theme Custom CSS, child theme (`inc/`) or custom plugin as appropriate.
- Header/navigation belongs in Header Builder/menu architecture.
- Form handling: Always map reference forms to native `[contact-form-7]` shortcode or Flatsome form elements; never embed raw HTML `<form>` trees.
- CPT Architecture: Custom Post Types belong in `flatsome-child/inc/custom-post-types.php` included via `functions.php`. BẮT BUỘC gọi `add_ux_builder_post_type('slug')` on `init` priority 20.
- CPT templates used by UX Builder must render `the_content()`.
- Media sideloading: Tag sideloaded media with `_source_url` postmeta to prevent duplicate asset downloads across multiple pages.
- Zero Raw DIV verification: run `skills/flatsome-architect/scripts/lint_ux_builder.py` on every saved page (`wp post get ID --field=post_content`), with `--blueprint` when the page came from `ref_to_flatsome.py`. 0 errors required.
- After Flatsome/theme updates or imports, clear transient cache, regenerate Kirki cache, save permalinks, and rerun visual QA.

