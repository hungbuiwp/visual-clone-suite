# CPT + WooCommerce Architecture V9.0

## CPT

UX Builder can be enabled for a custom post type using the documented integration function,
and the CPT template must render `the_content()`.

For CPT listing:

```text
page content
→ calls reusable component
→ component owns query + card markup
```

Do not place raw `while ( have_posts() )` loops inside page/UX Builder content.

Preferred implementation choices:

1. registered custom UX Builder element;
2. child-plugin shortcode with reusable query/card renderer;
3. child-theme template only when template architecture is genuinely required.

`[blog_posts]` is not a generic CPT query in the verified 3.20.9 runtime.

## WooCommerce

Use native WooCommerce/Flatsome architecture for:

- product queries;
- product cards;
- product actions;
- custom Product Page blocks;
- Product Hooks where third-party functionality attaches to WooCommerce hooks.

Do not fake WooCommerce products with static page HTML when real product behavior is required.
