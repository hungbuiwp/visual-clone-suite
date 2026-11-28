<?php
/**
 * Flatsome Child Theme Functions
 *
 * All customizations, hooks, filters, and shortcodes should be added here.
 * Do not modify the parent theme directly to preserve seamless updates.
 */

// Enqueue child theme styles (Flatsome parent enqueues this automatically, but standard practice)
add_action( 'wp_enqueue_scripts', function () {
    wp_enqueue_style(
        'flatsome-child-custom-style',
        get_stylesheet_directory_uri() . '/style.css',
        array( 'flatsome-main' ),
        wp_get_theme()->get( 'Version' )
    );
}, 100 );

// Enable UX Builder on Custom Post Types
add_action( 'init', function () {
    if ( function_exists( 'add_ux_builder_post_type' ) ) {
        // add_ux_builder_post_type( 'custom_cpt_slug' );
    }
} );

// Example: Dynamic Single Product Layout override using UX Blocks
add_filter( 'flatsome_product_block', function ( $block, $product ) {
    // Example: If product belongs to category 'custom-layout-cat', load custom block
    // if ( is_a( $product, 'WC_Product' ) && has_term( 'custom-layout-cat', 'product_cat', $product->get_id() ) ) {
    //     return 'custom-product-block-slug';
    // }
    return $block;
}, 10, 2 );
