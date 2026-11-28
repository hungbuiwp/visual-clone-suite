# Official UX Themes Docs Cross-check — 2026-09-24

Official Flatsome collection reviewed again across its documented categories.

Important source-supported points:

- UX Blocks are reusable content that can be inserted into pages, widgets and Theme Options via shortcode.
- Flatsome Studio is available where UX Builder can be used and is enabled under Flatsome → Advanced → Integrations.
- Mega Menu uses a UX Block assigned to the menu item's Design setting; each assigned layout should use a unique block.
- Page templates are selectable per page and from UX Builder page settings.
- Custom product layouts can be assigned globally, per category or per single product.
- Product Page elements are available inside the custom product layout Builder.
- Plugin functionality attached to WooCommerce hooks may require the Product Hooks element or custom re-hooking in custom product layouts.
- Shop header can be built as a UX Block and inserted into the WooCommerce/Shop header setting.
- Custom CSS belongs in theme Custom CSS options or a child theme; do not modify parent theme CSS.
- Custom fonts can be applied separately to base, navigation, heading and alt-font selectors; default Google Fonts can be disabled in Typography settings.
- To enable UX Builder on a custom post type, its template must render `the_content()`.
- Official theme hooks documentation currently lists 67 actions and 67 filters.
- The theme status panel can identify overridable template files and help track template-version changes.

Video-only tutorial pages were not treated as detailed textual specifications; runtime/source metadata is used where the page itself exposes no technical detail.
