# Native Shortcode Map V9.0

Verified against the supplied Flatsome 3.20.9 source.

| Need | Runtime shortcode / native primitive | Notes |
|---|---|---|
| section | `[section]` | native full-width section |
| row | `[row]` | major layout |
| column | `[col]` | responsive spans, padding, background, radius |
| stack | `[ux_stack]` | linear flex-like grouping |
| image | `[ux_image]` | media |
| image/content card | `[ux_image_box]` | use only if generated structure matches |
| icon/content | `[featured_box]` | Builder name: Icon Box |
| text box | `[text_box]` | positioned overlay/text block |
| button | `[button]` | CTA |
| spacer | `[gap]` | supports `height`, `height__md`, `height__sm` |
| tabs | `[tabgroup]` + `[tab]` | stateful content |
| FAQ | `[accordion]` + `[accordion-item]` | note hyphen; NOT `[accordion_item]` |
| menu list | `[ux_menu]` + `[ux_menu_link]` | native UX Menu |
| blog posts | `[blog_posts]` | native WP posts only in 3.20.9 runtime query |
| products | `[ux_products]` | WooCommerce products |
| slider | `[ux_slider]` | Flickity-backed slider |
| banner | `[ux_banner]` | background/overlay composition |

## Important CPT correction

In Flatsome 3.20.9:

```text
[blog_posts] posts="8"
```

`posts` is a **count**, not a custom post-type slug.

The runtime query uses:

```text
post_type = post
```

by default.

Therefore this is not a valid generic CPT architecture:

```text
[blog_posts posts="doctor"]
```

For arbitrary CPT lists, use a reusable custom component/shortcode/Builder element in a
child plugin/theme, or another source-verified native mechanism.

Do not write the loop directly inside page content.
