# UX Builder In-Depth Reference & Customization

UX Builder is the proprietary drag-and-drop live page builder built into Flatsome. It operates by generating standard WordPress shortcodes wrapped with structured meta information (`_ux_builder_data`).

---

## 1. Enabling UX Builder on Custom Post Types (CPT)

By default, UX Builder is active only for `page`, `post`, and `blocks`. To enable it for any custom post type:

```php
// Add to child theme's functions.php
add_action( 'init', function () {
    if ( function_exists( 'add_ux_builder_post_type' ) ) {
        add_ux_builder_post_type( 'portfolio' );
        add_ux_builder_post_type( 'service' );
        add_ux_builder_post_type( 'landing_page' );
    }
} );
```

> [!IMPORTANT]
> **Template Requirement**: The single template file for the CPT (e.g., `single-service.php`) **must** output the content using WordPress's standard `the_content()` loop. Without `the_content()`, UX Builder cannot render or save live updates in the frontend iframe.

---

## 2. Registering Custom Elements in UX Builder

To create a new visual element in UX Builder, you need two steps:
1. Register standard WordPress shortcode via `add_shortcode()`.
2. Register the UX Builder options schema inside `ux_builder_setup`.

### Complete Working Example: Custom Callout Box

```php
// 1. Frontend Shortcode Callback
add_shortcode( 'my_callout_box', function ( $atts, $content = null ) {
    $atts = shortcode_atts( array(
        'title'       => 'Default Title',
        'badge'       => 'New',
        'badge_color' => '#f39c12',
        'button_text' => 'Learn More',
        'button_url'  => '#',
        'visibility'  => '',
        'class'       => '',
    ), $atts );

    ob_start();
    ?>
    <div class="my-callout-box <?php echo esc_attr( $atts['class'] ); ?> <?php echo esc_attr( $atts['visibility'] ); ?>">
        <?php if ( ! empty( $atts['badge'] ) ) : ?>
            <span class="my-badge" style="background-color: <?php echo esc_attr( $atts['badge_color'] ); ?>;">
                <?php echo esc_html( $atts['badge'] ); ?>
            </span>
        <?php endif; ?>

        <h3><?php echo esc_html( $atts['title'] ); ?></h3>
        <div class="content"><?php echo do_shortcode( $content ); ?></div>

        <?php if ( ! empty( $atts['button_text'] ) ) : ?>
            <a href="<?php echo esc_url( $atts['button_url'] ); ?>" class="button primary is-small">
                <?php echo esc_html( $atts['button_text'] ); ?>
            </a>
        <?php endif; ?>
    </div>
    <?php
    return ob_get_clean();
} );

// 2. UX Builder Inspector Controls Schema
add_action( 'ux_builder_setup', function () {
    add_ux_builder_shortcode( 'my_callout_box', array(
        'name'      => __( 'My Callout Box', 'flatsome' ),
        'category'  => __( 'Content', 'flatsome' ),
        'priority'  => 10,
        'info'      => '{{ title }}',
        'wrap'      => true,
        'options'   => array(
            'title' => array(
                'type'    => 'textfield',
                'heading' => __( 'Title', 'flatsome' ),
                'default' => 'Default Title',
                'auto_focus' => true,
            ),
            'badge' => array(
                'type'    => 'textfield',
                'heading' => __( 'Badge Text', 'flatsome' ),
                'default' => 'New',
            ),
            'badge_color' => array(
                'type'    => 'colorpicker',
                'heading' => __( 'Badge Color', 'flatsome' ),
                'default' => '#f39c12',
            ),
            'content' => array(
                'type'    => 'text-editor',
                'heading' => __( 'Content', 'flatsome' ),
                'default' => '<p>Insert your description here...</p>',
            ),
            'button_text' => array(
                'type'    => 'textfield',
                'heading' => __( 'Button Label', 'flatsome' ),
                'default' => 'Learn More',
            ),
            'button_url' => array(
                'type'    => 'textfield',
                'heading' => __( 'Button Link URL', 'flatsome' ),
                'default' => '#',
            ),
            'advanced_options' => array(
                'type'    => 'group',
                'heading' => __( 'Advanced', 'flatsome' ),
                'options' => array(
                    'visibility' => array(
                        'type'    => 'select',
                        'heading' => __( 'Visibility', 'flatsome' ),
                        'default' => '',
                        'options' => array(
                            ''                => __( 'Visible on all devices', 'flatsome' ),
                            'hide-for-medium' => __( 'Hide for Tablet and Mobile', 'flatsome' ),
                            'show-for-medium' => __( 'Show only on Tablet and Mobile', 'flatsome' ),
                            'show-for-small'  => __( 'Show only on Mobile', 'flatsome' ),
                        ),
                    ),
                    'class' => array(
                        'type'    => 'textfield',
                        'heading' => __( 'Custom CSS Class', 'flatsome' ),
                        'default' => '',
                    ),
                ),
            ),
        ),
    ) );
} );
```

---

## 3. Supported UX Builder Control Types

| Control Type | Description | Key Configuration Properties |
| :--- | :--- | :--- |
| `textfield` | Single-line text input | `default`, `placeholder`, `description` |
| `textarea` | Multi-line text input | `default`, `rows` |
| `select` | Dropdown menu | `options => array('val' => 'Label')`, `default` |
| `checkbox` | Boolean true/false toggle | `default => false` |
| `radio-buttons`| Segmented horizontal buttons | `options => array('val' => array('title' => 'Label'))` |
| `radio-images` | Visual image options | `options => array('grid' => 'thumb.svg', 'slider' => 'thumb.svg')` |
| `slider` | Numeric range scrubber | `min`, `max`, `step`, `unit => 'px'` |
| `col-slider` | Grid width slider (1-12 columns)| Responsive grid control |
| `colorpicker` | Color selection tool with alpha | `default => '#ffffff'` |
| `image` | WordPress media library image | Returns attachment ID or image URL |
| `gallery` | Multi-image selector | Returns comma-separated attachment IDs |
| `file` | File picker (e.g. SVGs, PDFs, MP4) | Selects uploaded files |
| `margins` | 4-sided margin/padding input | `default => '0px 0px 0px 0px'` |
| `text-editor` | TinyMCE rich-text editor | Formatted content |
| `scrubfield` | Click-and-drag number adjustment| Fast numeric slider |
| `group` | Accordion grouping container | Houses nested `options` array |

### Conditional Display of Controls
Show or hide options based on another field's value using the `conditions` key:
```php
'sub_option' => array(
    'type'       => 'textfield',
    'heading'    => 'Special Field',
    'conditions' => 'style == "custom" && enable_feature == "true"',
),
```

---

## 4. Modifying or Removing Built-In Elements

You can modify properties of any default Flatsome element (such as adding custom presets or changing defaults) or remove elements completely:

```php
add_action( 'ux_builder_setup', function () {
    // 1. Remove an element from the UX Builder library
    if ( function_exists( 'ux_builder_remove_element' ) ) {
        ux_builder_remove_element( 'ux_hotspot' );
        ux_builder_remove_element( 'ux_lottie' );
    }

    // 2. Modify an existing element's options
    if ( function_exists( 'ux_builder_edit_element' ) ) {
        ux_builder_edit_element( 'button', array(
            'options' => array(
                'custom_badge' => array(
                    'type'    => 'textfield',
                    'heading' => 'Custom Button Badge',
                ),
            ),
        ) );
    }
} );
```

---

## 5. UX Blocks (`[block]`) Mastery

UX Blocks allow designing any component once in UX Builder and embedding it anywhere.

### Shortcode Syntax
- By Slug (recommended for portability):
  `[block id="header-promo-banner"]`
- By Post ID:
  `[block id="452"]`

### PHP Helpers
```php
// Render block directly inside template files or hooks
if ( function_exists( 'flatsome_get_block' ) ) {
    echo flatsome_get_block( 'header-promo-banner' );
} else {
    echo do_shortcode( '[block id="header-promo-banner"]' );
}
```

### Strategic Use Cases for UX Blocks
1. **Mega Menus**: In **Appearance > Menus**, insert `[block id="menu-cat-shoes"]` inside a menu item description or custom link.
2. **Global Header & Footer**: Assign a block to **Customizer > Header > HTML Elements** or **Customizer > Footer > Custom Footer Block**.
3. **Product Page Overrides**: Design custom single product layouts with WooCommerce element shortcodes and assign them in **Customizer > WooCommerce > Product Page**.
4. **Category Banners**: In **Products > Categories**, select a custom block for the category top banner.
