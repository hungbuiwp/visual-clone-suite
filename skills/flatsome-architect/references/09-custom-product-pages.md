# Custom product page layouts

Official UX Themes documentation supports custom product page layouts at three scopes:

```text
global
product category
individual product
```

The documented workflow uses UX Blocks. When editing the custom product layout with UX
Builder, a Product Page category of elements becomes available.

The verified 3.20.9 Builder source contains Product Page elements for gallery, title,
rating, price, short description, add-to-cart, meta, upsells, tabs, related products,
product hooks, breadcrumbs and next/previous navigation.

Important rule: if plugins inject functionality through WooCommerce hooks, the custom
layout may need the Product Hooks element or explicit re-hooking. Do not omit hook-driven
plugin output merely because the custom layout visually resembles the reference.

Clone order:

1. determine global/category/product scope;
2. create/select the correct UX Block;
3. build product structure with Product Page elements;
4. restore required Woo/plugin hooks;
5. apply visual styling;
6. test real variable/simple products, not only one demo product.
