# Flatsome Hooks / Extension Strategy 8.2

The official hooks reference exposes a large extension surface (67 actions and 67 filters
at the time reviewed).

Clone work should prefer hooks when content/behavior belongs to an existing theme or
WooCommerce lifecycle rather than duplicating core templates.

Common useful areas include:

- before/after header and footer;
- before/after page and page content;
- product box/image tools;
- product title/actions;
- before/after product page/images;
- mini-cart extension points;
- sidebar menu extension points;
- shop/product filters such as custom product block selection.

Rules:

- do not modify parent theme files;
- use child theme/plugin code;
- prefer documented hooks to copied templates when possible;
- if overriding templates is unavoidable, track Flatsome/WooCommerce template versions;
- after theme upgrades, review Flatsome → Status and re-run clone QA.
