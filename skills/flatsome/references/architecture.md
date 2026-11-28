# Flatsome Architecture & Codebase Structure

Flatsome is an ultra-fast, responsive WordPress theme built primarily for WooCommerce and e-commerce stores, powered by UX-Themes' custom visual page builder (**UX Builder**).

## 1. Directory Structure

```text
wp-content/themes/flatsome/
├── assets/                  # Compiled CSS, JS, fonts, and vendor libraries
│   ├── css/                 # flatsome.css, flatsome-shop.css, rtl.css
│   ├── js/                  # flatsome.js, woocommerce.js, pjax.js
│   └── fonts/               # Theme icons & icon fonts
├── inc/                     # Core PHP Engine
│   ├── admin/               # Admin panel, Kirki Customizer, Envato wizard, Theme Options
│   │   ├── customizer/      # Header builder, customizer configs & resets
│   │   ├── kirki/           # Kirki customizer framework
│   │   └── options/         # Modular theme options (layout, header, footer, woo, etc.)
│   ├── blocks/              # Gutenberg block wrappers for UX Builder
│   ├── builder/             # UX Builder Core engine & element definitions
│   │   ├── core/            # Server-side schema, actions, helpers
│   │   └── shortcodes/      # Element option definitions (row, banner, slider, etc.)
│   ├── classes/             # OOP classes (Flatsome, Flatsome_Icon, Flatsome_Relay, etc.)
│   ├── extensions/          # Flatsome extensions (UX Blocks, etc.)
│   ├── functions/           # Core setup, conditionals, global functions, custom CSS
│   ├── helpers/             # Frontend, shortcode, grid, WooCommerce helpers
│   ├── integrations/        # 3rd party integrations (RankMath, Yoast SEO, WPML, etc.)
│   ├── post-types/          # Custom post types: blocks (`blocks`), portfolio (`featured_item`)
│   ├── shortcodes/          # Frontend shortcode renderers (row, banner, slider, etc.)
│   ├── structure/           # Hooks & template markup (header, footer, posts, pages)
│   ├── widgets/             # Flatsome custom widgets (recent posts, blocks, upsell)
│   ├── woocommerce/         # WooCommerce custom fields, layout structure, hooks
│   └── init.php             # Main theme bootstrap file
├── template-parts/          # Reusable template components (header, footer, posts)
├── woocommerce/             # Overrides of WooCommerce template files
├── functions.php            # Loads inc/init.php
└── style.css                # Theme metadata (Version 3.20.x+)
```

---

## 2. Bootstrapping Flow (`inc/init.php`)

When WordPress initializes Flatsome:
1. **API Constants**: `UXTHEMES_API_URL`, `UXTHEMES_ACCOUNT_URL`.
2. **Core Classes Loaded**:
   - `Flatsome`: Singleton controller for theme-level state.
   - `Flatsome_Options`: Options parser and fallback resolver.
   - `Flatsome_Icon`: Dynamic SVG and icon loader with caching.
   - `Flatsome_Relay`: Relay engine for modern pagination & infinite load.
3. **Core Functions**:
   - `function-conditionals.php`: Checks like `is_woocommerce_activated()`, `is_portfolio_activated()`.
   - `function-setup.php`: Enqueues scripts, styles, registers nav menus, configures Pjax.
   - `function-global.php`: Global template utilities (`flatsome_dummy_image()`, `get_theme_mod()`).
4. **Structure & Markup Hooks**:
   - `structure-header.php`: Hooked to `flatsome_header_elements`, `wp_head`, `flatsome_after_header`.
   - `structure-footer.php`: Footers 1 & 2, absolute footer.
   - `structure-posts.php` & `structure-pages.php`: Blog and page templates.
5. **Shortcodes & UX Builder**:
   - Registers all built-in shortcodes (`[row]`, `[section]`, `[ux_banner]`, `[ux_products]`).
   - Hooks into `ux_builder_setup` to load shortcode inspector UI definitions.
6. **WooCommerce Integration (if active)**:
   - Custom fields (`class-wc-product-data-fields.php`).
   - Modular structure: cart, checkout, category headers, single product custom layout renderer (`structure-wc-single-product-custom.php`).

---

## 3. Responsive Grid & Breakpoints

Flatsome utilizes a 12-column flexbox grid system with responsive attributes:

| Breakpoint | Key | Pixel Width | Dashicon / Label | Description |
| :--- | :--- | :--- | :--- | :--- |
| **Desktop** | `lg` | > 850px / 1000px | Desktop (`col span="X"`) | Default styling |
| **Tablet** | `md` | 550px – 850px | Tablet (`span__md="X"`) | Medium screen columns & visibility |
| **Mobile** | `sm` | < 550px | Smartphone (`span__sm="X"`) | Mobile column widths & stacked views |

### Grid Classes
- Rows: `.row`, `.row-small`, `.row-large`, `.row-collapse`, `.align-equal`, `.align-middle`, `.align-bottom`.
- Columns: `.col`, `.large-X`, `.medium-X`, `.small-X`, `.col-first`, `.col-last`.
- Visibility: `.hide-for-medium`, `.show-for-medium`, `.hide-for-small`, `.show-for-small`.

---

## 4. Key Custom Post Types

1. **UX Blocks (`blocks`)**:
   - Slug: `blocks`
   - Purpose: Reusable template segments built via UX Builder.
   - Embed syntax: `[block id="block-slug-or-id"]` or in PHP `echo do_shortcode('[block id="123"]');`.
   - Common use cases: Mega menus, Header HTML elements, Custom Footer, Custom Single Product Layouts, Archive headers, Fly-out sidebars.

2. **Portfolio (`featured_item`)**:
   - Slug: `featured_item`
   - Taxonomy: `featured_item_category`
   - Activated via Theme Options (`fl_portfolio`).
