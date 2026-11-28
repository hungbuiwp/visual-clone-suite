# WooCommerce in Flatsome

The official documentation covers WooCommerce setup, products, attributes, categories,
shipping, checkout, accounts and coupons. For visual cloning, the important rule is to
preserve WooCommerce as the data/commerce engine rather than recreating shop UI as
static page markup.

The verified Builder source exposes Shop-oriented elements including product lists,
product grids, categories, featured/bestseller/recent/sale/top-rated variants, product
flip, payment icons and related shop components.

Use native shop/product elements when they can reproduce the target. Custom CSS may
refine presentation, but product data, price, stock, variation and cart behavior should
remain WooCommerce-driven.

## Shop header

UX Themes documents a UX Block workflow for a Builder-editable shop header: build the
content as a Block and assign its shortcode in the WooCommerce/Advanced shop-header
setting.

## Variation features

Current docs include variation swatches and additional variation images. When cloning a
product experience, verify whether the source relies on these built-in Flatsome features
before introducing another plugin or custom implementation.
