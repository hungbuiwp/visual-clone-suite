# Flatsome Snippets, Customizations & Pro Tips

Curated collection of tested code snippets, filters, and optimizations from official UX Themes documentation and production Flatsome implementations.

---

## 1. Flatsome Pjax (PushState AJAX Navigation)

Introduced in Flatsome 3.18+ (stable in 3.19+/3.20+), Pjax enables seamless page transitions without full page reload.

### Pjaxify WooCommerce My Account Navigation Links
```php
add_filter( 'experimental_flatsome_pjax', function ( $args ) {
    if ( is_account_page() ) {
        $args['entries'][] = array(
            'selectors'           => array( '.woocommerce-MyAccount-navigation a' ),
            'processing_elements' => array(
                '.woocommerce-MyAccount-content' => array(
                    'style'    => 'spotlight',
                    'position' => 'sticky',
                ),
            ),
            'scroll_to'           => '.woocommerce-MyAccount-content',
        );
    }
    return $args;
} );
```

### Re-initializing Third-Party JavaScript After Pjax Refresh
When new HTML is inserted dynamically via Pjax, external scripts (e.g., carousels, custom selectors, tooltips) must re-bind:

```javascript
jQuery(document).on('experimental-flatsome-pjax-request-done', function (event) {
    // Re-initialize custom scripts or plugins here
    console.log('Flatsome Pjax navigation finished, re-binding plugins...');
    if (typeof myCustomInitFunction === 'function') {
        myCustomInitFunction();
    }
});
```

---

## 2. Lightbox (Magnific Popup) Customization

### Move Close Button Inside the Modal Container
```php
add_filter( 'flatsome_lightbox_close_btn_inside', '__return_true' );
```

### Customize Modal Close Button Markup
```php
add_filter( 'flatsome_lightbox_close_button', function ( $html ) {
    return '<button title="Close (Esc)" type="button" class="mfp-close"><i class="icon-angle-left"></i> Close</button>';
} );
```

### Triggering Custom Inline Lightbox via Shortcode / HTML
```html
<a href="#my-custom-modal" class="button primary open-popup-link">Open Modal</a>

<div id="my-custom-modal" class="lightbox-white mfp-hide" style="max-width: 600px; padding: 25px; margin: auto; background: #fff;">
    <h3>Contact Support</h3>
    [contact-form-7 id="123" title="Support Form"]
</div>
```

---

## 3. Disabling URL Hash / History Updates in Infinite Scroll

When users scroll through catalog products, Flatsome by default updates the browser address bar. To disable this history push:

```php
add_filter( 'flatsome_infinite_scroll_params', function ( $params ) {
    $params['history'] = false;
    return $params;
} );
```

---

## 4. Customizing Social Follow & Share Channels

### Add TikTok / Telegram to Follow Links
```php
add_filter( 'flatsome_follow_links', function ( $links ) {
    $links['tiktok'] = array(
        'name'  => 'TikTok',
        'icon'  => 'icon-tiktok',
        'url'   => 'https://tiktok.com/@yourbrand',
    );
    $links['telegram'] = array(
        'name'  => 'Telegram',
        'icon'  => 'icon-telegram',
        'url'   => 'https://t.me/yourbrand',
    );
    return $links;
} );
```

---

## 5. Adding Custom Fonts (No Plugins Required)

Flatsome provides native font management:
1. Go to **Flatsome > Advanced > Custom Fonts**.
2. Click **Add New Font**, upload `.woff2`, `.woff`, or `.ttf` files for Regular, Bold, Italic.
3. Once saved, open **Customizer > Style > Typography**. The uploaded custom font will appear at the top of the font family select list!

---

## 6. Performance & Caching Configuration

### Cache Exclusion Rules (WP Rocket, LiteSpeed, W3TC, Cloudflare)
- Never combine or defer inline script `flatsomePjax` or `var flatsomeVars`.
- Exclude UX Builder endpoints from cache:
  - `/?uxb_iframe=*`
  - `/*ux-builder*`
  - `/wp-admin/admin-ajax.php`
- In **Flatsome > Advanced > Performance**:
  - Enable **Preload Google Fonts** (or host locally).
  - Enable **Disable emoji scripts**.
  - Enable **Load CSS asynchronously** if not conflicting.
