# Flatsome QA Repair Map 8.2

Use QA evidence to choose the smallest correct Flatsome repair layer.

## Section drift

Check:
- Section padding/height;
- Row width/max-width;
- page template/header mode;
- previous section bottom spacing.

## Wrong columns

Check:
- Row layout;
- column spans at large/medium/small;
- row gap/collapse mode;
- nested Row vs Stack misuse.

## Wrong micro-layout

Check:
- Stack direction/alignment/gap;
- Button/Icon Box/Image Box internal settings.

## Wrong banner crop

Check:
- correct image asset;
- Banner/Section background size;
- position/focal point;
- element height/aspect ratio.

## Wrong navigation

Check:
- Header Builder desktop/mobile regions;
- menu location;
- sidebar/mobile menu;
- menu Design/UX Block for mega menu.

## Wrong product cards

Check:
- WooCommerce/product data first;
- product/card loop settings;
- correct Products element;
- hooks/badges/actions;
- only then CSS.

## Wrong custom product page

Check:
- selected custom Product Page block;
- Product Page elements;
- Product Hooks element for plugin-hook content;
- global/category/product assignment priority.

## Wrong reusable area

Move shared/injected content to UX Block rather than duplicating page markup.

## Persistent custom behavior

Use hook/filter in child theme/plugin. Do not patch parent templates.
