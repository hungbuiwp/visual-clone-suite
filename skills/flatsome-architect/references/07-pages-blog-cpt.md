# Pages, blog and custom post types

## Page templates

Page templates control page-level shell/layout and are separate from UX Builder body
content. UX Themes documents that template options can be accessed from the UX Builder
settings/cog as well as the normal page editor.

The supplied 3.20.9 source includes blank/landing, left/right sidebar, transparent
header, single-page navigation, header-on-scroll and other page templates. See
`page-templates-source.md` for the source-derived list.

## Blog

Prefer Flatsome's blog/archive/single infrastructure for normal blog content. If a
reference requires a custom blog layout, use the native blog elements/templates or
purpose-built template customization rather than turning posts into static page cards.

## Custom post types

Official docs state that UX Builder can be enabled for custom post types through the
supported builder filter, and the CPT template must render `the_content()` for Builder
content to appear.

For clone projects:

- use CPTs when the content is genuinely structured/repeated;
- keep content/data separate from one-off page decoration;
- enable UX Builder only when editors really need Builder-driven body layouts;
- use a child theme/plugin for registration/filter code.
