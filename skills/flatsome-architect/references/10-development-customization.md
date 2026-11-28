# Safe customization and development

## CSS

Official docs place project custom CSS under Flatsome → Advanced → Custom CSS. The
supplied theme's `style.css` also explicitly directs custom CSS there or to a child
theme.

For clone work:

- use a short project namespace/class when possible;
- target stable component classes rather than fragile long generated selectors;
- prefer native settings before CSS;
- avoid global overrides that alter unrelated Flatsome/Woo components.

## PHP

The supplied parent `functions.php` explicitly advises against editing the parent theme
and directs customization to a child theme. Use a child theme or project plugin for
persistent PHP changes.

## Shortcodes

Official docs recommend using UX Builder itself to generate styled shortcode markup when
you need a shortcode representation. The supplied 3.20.9 source registers more than 100
runtime shortcode tags; use the Builder/native APIs rather than inventing undocumented
attributes.

## Hooks

Current official hook documentation lists 67 Flatsome actions and 67 filters. Hooks are
appropriate for integration and layout insertion points; they are not a substitute for
normal UX Builder page structure.

## Fonts

Current official docs state that selected Google Fonts are downloaded and served locally
from `/wp-content/fonts/` by default in modern Flatsome, with local hosting encouraged for
privacy/GDPR. During clone QA, confirm that the expected font actually loaded before
changing geometry to compensate for fallback-font wrapping.
