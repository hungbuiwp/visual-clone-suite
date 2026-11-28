# Flatsome WooCommerce Layouts & Product Page Customization

Flatsome provides native deep integration with WooCommerce, allowing store builders to craft custom product pages and catalog designs without writing complex template files.

---

## 1. Single Product Page Architecture

Flatsome offers two approaches for single product page design:

1. **Standard Customizer Layout Presets**:
   - Right Sidebar / Left Sidebar
   - Wide Gallery / Gallery Horizontal
   - Stacked Images / Cascading
   - Transparent Header / Full Width
2. **Custom Product Layout with UX Builder (Block-based)**:
   - Create a reusable **UX Block** (e.g. `Product Layout - High End Tech`).
   - Use dedicated Flatsome product shortcodes.
   - Assign the layout globally in **Customizer > WooCommerce > Product Page > Custom Product Layout**, or per category / per product.

---

## 2. Dedicated Single Product Shortcodes

When designing a Custom Product Layout in UX Builder or standard shortcode blocks, use these native components:

| Shortcode | Purpose | Key Attributes |
| :--- | :--- | :--- |
| `[ux_product_gallery]` | Main image gallery & thumbnails | `style="normal\|vertical\|full-width\|stacked"`, `grid_layout="2\|1-2\|3-1-2"`, `slider_type="fade"` |
| `[ux_product_title]` | Product title | `size="normal\|large\|larger"` |
| `[ux_product_price]` | Price display | `size="normal\|large\|larger"` |
| `[ux_product_rating]` | Star ratings & review link | Displays WooCommerce review stars |
| `[ux_product_excerpt]`| Short description | Outputs product short description |
| `[ux_product_add_to_cart]` | Quantity input & Add to Cart button | Supports simple, variable, grouped, and affiliate products |
| `[ux_product_meta]` | SKU, Category, and Tag metadata | Outputs WooCommerce product metadata |
| `[ux_product_breadcrumbs]` | Breadcrumb path navigation | Home > Category > Product |
| `[ux_product_tabs]` | Additional information & reviews | `style="tabs\|pills\|sections\|accordions"`, `align="left\|center\|right"` |
| `[ux_product_upsell]` | Upsell product grid/slider | `style="grid\|slider"`, `columns="4"`, `type="row"` |
| `[ux_product_related]`| Related products | `style="grid\|slider"`, `columns="4"` |
| `[ux_product_hook]` | Triggers standard WC action hook | `hook="woocommerce_before_single_product_summary"` |

### Blueprint: Two-Column Modern Product Layout Shortcode

```html
[row]
    [col span="6" span__sm="12"]
        [ux_product_gallery style="vertical"]
    [/col]
    [col span="6" span__sm="12"]
        [ux_product_breadcrumbs]
        [ux_product_title size="large"]
        [ux_product_rating]
        [ux_product_price size="large"]
        [ux_product_excerpt]
        [gap height="15px"]
        [ux_product_add_to_cart]
        [gap height="15px"]
        [ux_product_meta]
        [share]
    [/col]
[/row]

[gap height="30px"]

[row]
    [col span="12"]
        [ux_product_tabs style="sections"]
    [/col]
[/row]

[gap height="30px"]

[row]
    [col span="12"]
        [ux_product_related columns="4"]
    [/col]
[/row]
```

---

## 3. Product Catalog & Grid Customization

### Native Shortcode: `[ux_products]`
Use `[ux_products]` anywhere (homepages, landing pages, category descriptions):

```html
[ux_products type="row" columns="4" col_spacing="normal" cat="featured,sale" orderby="popularity" order="desc" show_cat="true" show_rating="true" show_price="true" show_add_to_cart="true" image_hover="zoom"]
```

### Supported `[ux_products]` Types:
- `type="row"`: Standard responsive flex grid.
- `type="slider"`: Carousel with arrow controls and pagination dots.
- `type="grid"`: Flatsome visual grid layout.
- `type="masonry"`: Dynamic staggered masonry card layout.

---

## 4. Native Variation Swatches

Flatsome includes built-in attribute variation swatches (color circles, image swatches, and text labels) without requiring third-party plugins:

1. **Configuring Attributes**:
   - Go to **Products > Attributes**.
   - Set attribute type to **Color**, **Image**, or **Label**.
   - Configure term values and assign HEX color codes or thumbnail images.
2. **Display Settings**:
   - Navigate to **Customizer > WooCommerce > Product Catalog > Swatches**.
   - Enable swatches on product cards inside catalog loops.
   - Adjust shape (Round vs Square), sizing, and minimum count before truncation.

---

## 5. Catalog Mode (Inquiry / B2B)

When a store needs to display items without direct online purchasing:
1. Navigate to **Customizer > WooCommerce > Catalog Mode**.
2. Features:
   - Hide Add to Cart buttons.
   - Hide or replace prices with custom text (e.g., "Contact for Pricing").
   - Replace cart button with custom HTML, shortcode, or modal contact button.

---

## 6. Mini-Cart & Off-Canvas Drawer

Configured in **Customizer > Header > Cart**:
- **Cart Style**: Dropdown menu or Off-Canvas slide-out cart.
- **Cart Icon**: Bag, basket, cart, or custom SVG.
- **Free Shipping Threshold Bar**: Native progress bar showing how much more the user needs to spend to unlock free shipping.
