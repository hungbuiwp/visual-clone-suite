# Flatsome Theme Hooks & Filters Catalog

Flatsome provides 67 actions and 67 filters, allowing developers to extend, alter, and inject functionality anywhere in the theme without modifying core template files.

---

## 1. Key Action Hooks

### Header & Navigation
- `flatsome_after_body_open`: Fired right after the opening `<body>` tag. Perfect for GTM/analytics noscript tags.
- `flatsome_before_header`: Precedes the header container. Ideal for global top alert bars or notices.
- `flatsome_header_wrapper`: Wrapped inside the `<header>` element.
- `flatsome_header_background`: Hook for rendering custom header video or background overlays.
- `flatsome_header_elements`: Injects custom items into the header element loop.
- `flatsome_after_header_bottom`: Below the bottom navigation bar.
- `flatsome_after_header`: Immediately following the closing `</header>` tag.

### Page, Post & Layout Content
- `flatsome_before_page`: Top of the main page wrapper.
- `flatsome_before_page_content`: Above the primary page loop / UX content.
- `flatsome_after_page_content`: Below the primary page content.
- `flatsome_after_page`: Bottom of the main page wrapper.
- `flatsome_breadcrumb`: Renders breadcrumb trails.
- `flatsome_before_comments`: Directly above the comment list and comment form.
- `flatsome_before_blog` / `flatsome_after_blog`: Surrounding the blog archive post list.
- `flatsome_blog_post_before` / `flatsome_blog_post_after`: Inside each individual post item in the archive loop.

### Footer
- `flatsome_before_footer`: Precedes the `<footer>` container.
- `flatsome_footer`: Inside the main footer area.
- `flatsome_after_footer`: Appears beneath the footer.
- `flatsome_absolute_footer_primary`: Primary column of the bottom copyright bar.
- `flatsome_absolute_footer_secondary`: Secondary column of the bottom copyright bar.

### WooCommerce Actions
- `flatsome_before_product_page`: Above single product summary and gallery.
- `flatsome_after_product_page`: Beneath related products and upsells on single product pages.
- `flatsome_before_product_images`: Above gallery thumbnails and main image.
- `flatsome_after_product_images`: Beneath single product image gallery.
- `flatsome_before_product_sidebar`: Inside the product sidebar if enabled.
- `flatsome_product_box_actions`: Quick-view and wishlist action buttons inside catalog product cards.
- `flatsome_product_box_tools_top` / `flatsome_product_box_tools_bottom`: Overlays on catalog product boxes.
- `flatsome_product_title`: Product card title in catalog loops.
- `flatsome_sale_flash`: Renders custom percentage or text sale bubble.
- `flatsome_before_mini_cart_total`: Above the subtotal in the off-canvas/dropdown mini-cart.
- `flatsome_after_mini_cart_contents`: Below cart items in mini-cart.
- `flatsome_cart_sidebar`: Inside the cart summary sidebar.

---

## 2. Key Filters Catalog

### Layout & Theme Core Filters
| Filter Name | Parameters | Purpose | Example |
| :--- | :--- | :--- | :--- |
| `flatsome_header_class` | `$classes` (array) | Modify CSS classes on `<header>` | Add `.header-shadow` conditionally |
| `flatsome_main_class` | `$classes` (array) | Modify CSS classes on `<main id="main">` | Toggle full-width layout classes |
| `flatsome_sidebar_class` | `$classes` (array) | Modify CSS classes on sidebars | Add sticky sidebar class |
| `flatsome_viewport_meta` | `$meta` (string) | Modify `<meta name="viewport">` | Change viewport zoom constraints |
| `flatsome_maintenance_mode` | `$enabled` (bool) | Conditionally enable maintenance mode | Whitelist specific user IPs |

### WooCommerce & UX Layout Filters
| Filter Name | Parameters | Purpose | Example |
| :--- | :--- | :--- | :--- |
| `flatsome_product_block` | `$block_id, $product` | Dynamically override product layout block | Set custom layout per category/brand |
| `flatsome_product_block_primary_term_id` | `$term_id, $product` | Define primary category for layout resolution | Integrates with RankMath/Yoast SEO |
| `flatsome_product_labels` | `$labels, $product` | Customize product badges/bubbles | Add custom "Bestseller" badge |
| `flatsome_new_flash_html` | `$html, $post, $product` | Customize the "NEW" badge markup | Style new arrival bubble |
| `flatsome_product_box_classes` | `$classes` (array) | Add classes to catalog product cards | Add hover effects or borders |
| `flatsome_disable_mini_cart` | `$disable` (bool) | Conditionally disable mini cart popup | Disable mini-cart on checkout page |
| `flatsome_show_buy_now_button` | `$show` (bool) | Toggle direct 1-click Buy Now button | Show only for simple in-stock products |
| `flatsome_infinite_scroll_params` | `$params` (array) | Tune infinite scroll and pagination | Disable history pushState on scroll |

### Search, AJAX & Navigation Filters
| Filter Name | Parameters | Purpose |
| :--- | :--- | :--- |
| `experimental_flatsome_pjax` | `$args` (array) | Configure Pjax pushState navigation entries & selectors |
| `flatsome_ajax_search_query` | `$query, $args` | Alter WP_Query arguments for live search |
| `flatsome_ajax_search_post_type`| `$post_types` (array) | Include custom post types in live header search |
| `flatsome_payment_icons` | `$icons` (array) | Add, reorder, or remove supported payment SVG icons |
| `flatsome_share_links` | `$links` (array) | Add or filter social media share channels |
| `flatsome_follow_links` | `$links` (array) | Add or filter follow social icons |
| `flatsome_lightbox_close_button` | `$html` (string) | Customize Magnific Popup close button HTML |

---

## 3. Practical Hook & Filter Code Recipes

### Recipe 1: Dynamic Custom Product Layout by Category or Tag
```php
add_filter( 'flatsome_product_block', function ( $block, $product ) {
    if ( ! is_a( $product, 'WC_Product' ) ) {
        return $block;
    }

    // Assign layout slug 'shoes-layout' for products in 'shoes' category
    if ( has_term( 'shoes', 'product_cat', $product->get_id() ) ) {
        return 'shoes-product-layout'; // UX Block slug or numeric ID
    }

    // Assign layout for VIP sale items
    if ( has_term( 'vip-deal', 'product_tag', $product->get_id() ) ) {
        return 'vip-product-layout';
    }

    return $block;
}, 10, 2 );
```

### Recipe 2: Enable Live Search for Custom Post Types
```php
add_filter( 'flatsome_ajax_search_post_type', function ( $post_types ) {
    // Add portfolio and custom 'knowledgebase' post types to header search
    $post_types[] = 'featured_item';
    $post_types[] = 'knowledgebase';
    return $post_types;
} );
```

### Recipe 3: Customize Payment Icons in Footer
```php
add_filter( 'flatsome_payment_icons', function ( $icons ) {
    // Add MoMo or ZaloPay custom payment icon
    $icons['momo'] = array(
        'name'  => 'MoMo',
        'image' => get_stylesheet_directory_uri() . '/assets/img/momo.svg',
    );
    // Remove unwanted default icons
    unset( $icons['discover'] );
    unset( $icons['jcb'] );
    return $icons;
} );
```

### Recipe 4: Inject Global Notice Below Top Header
```php
add_action( 'flatsome_after_header_bottom', function () {
    if ( is_front_page() ) {
        echo '<div class="notice-top text-center bg-primary text-white py-1">';
        echo 'Free shipping on all orders over $99 this weekend only!';
        echo '</div>';
    }
} );
```
