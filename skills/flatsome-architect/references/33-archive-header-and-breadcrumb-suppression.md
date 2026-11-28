# WooCommerce Archive Header & Breadcrumb Hook Suppression V10.2

This reference documents the theme hook suppression patterns required when replacing Flatsome's default archive headers with custom layout elements or global breadcrumbs.

---

## 1. The Duplicate Header & Title Collision Problem

By default, Flatsome's archive template (`woocommerce/layouts/category.php` and `archive-product.php`) hooks standard title and result count elements into `woocommerce_before_shop_loop` and `flatsome_category_title`:
- Page title (`shop-page-title category-page-title page-title`)
- Default WooCommerce breadcrumbs
- Result count string ("Hiển thị 1–12 của 13 kết quả")
- Ordering dropdown

When a site implements custom category headers (such as a hero banner, custom intro, or an independent global breadcrumb strip like Rank Math), leaving these theme hooks active causes:
1. **Duplicate Page Titles**: The custom H1 collides with the theme's default title bar.
2. **Double Breadcrumb Strips**: The global breadcrumb appears, followed immediately by Flatsome's inner breadcrumb.
3. **Compounded Vertical Spacing**: The default shop title wrapper injects extra padding and borders above the product loop.

---

## 2. Standard Hook Suppression Pattern

To suppress duplicate archive header components cleanly without modifying parent theme files, add the following action removals in `flatsome-child/functions.php`:

```php
// Cleanly remove default Flatsome category title and breadcrumbs
add_action('init', function() {
    // Suppress default category title rendered by Flatsome
    remove_action('flatsome_category_title', 'woocommerce_template_single_title', 5);
    // Suppress default inner breadcrumbs
    remove_action('flatsome_category_title_breadcrumbs', 'woocommerce_breadcrumb', 20);
});

// Suppress duplicate shop-page-title when custom headers handle page context
add_action('woocommerce_before_shop_loop', function() {
    add_filter('woocommerce_show_page_title', '__return_false');
}, 5);
```

---

## 3. Global Independent Breadcrumb Integration

When integrating third-party breadcrumbs (e.g. Rank Math, Yoast) globally below the header:

```php
function xc_render_global_breadcrumb() {
    if (is_front_page()) {
        return;
    }
    
    // Ensure breadcrumbs render on all archives including WooCommerce taxonomies
    if (function_exists('rank_math_the_breadcrumbs')) {
        echo '<div class="xc-breadcrumb container relative">';
        rank_math_the_breadcrumbs();
        echo '</div>';
    }
}
add_action('flatsome_after_header', 'xc_render_global_breadcrumb', 15);
```

### Spacing Calibration
- Ensure the breadcrumb container offsets any `#wide-nav` bottom margin (e.g. `margin-bottom: 1%`) so vertical padding above and below the breadcrumb text remains symmetrical.
