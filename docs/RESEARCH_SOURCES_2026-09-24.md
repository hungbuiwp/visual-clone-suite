# Research Sources Used for 8.2

Reviewed on 2026-09-24.

## Flatsome / UX Themes

- https://docs.uxthemes.com/collection/1-flatsome
- https://docs.uxthemes.com/article/57-blocks-custom-post-type
- https://docs.uxthemes.com/article/246-how-to-use-flatsome-studio
- https://docs.uxthemes.com/article/391-how-to-create-a-mega-menu-dropdown
- https://docs.uxthemes.com/article/48-page-templates
- https://docs.uxthemes.com/article/245-how-to-create-a-custom-product-page
- https://docs.uxthemes.com/article/247-custom-product-page-layout-shortcodes
- https://docs.uxthemes.com/article/233-how-to-edit-shop-header-with-ux-builder
- https://docs.uxthemes.com/article/235-how-to-add-and-edit-custom-css
- https://docs.uxthemes.com/article/224-add-custom-fonts-to-flatsome
- https://docs.uxthemes.com/article/221-how-to-enable-ux-builder-for-custom-post-types
- https://docs.uxthemes.com/article/385-hooks
- https://docs.uxthemes.com/article/414-system-status

Local source audit basis:
- user-provided Flatsome 3.20.9 theme archive
- only extracted metadata is included; no proprietary theme source is redistributed.

## QA / browser / visual testing

- https://playwright.dev/docs/test-snapshots
- https://playwright.dev/docs/api/class-page
- https://playwright.dev/docs/api/class-locator
- https://playwright.dev/docs/aria-snapshots
- https://playwright.dev/docs/best-practices
- https://github.com/mapbox/pixelmatch
- https://github.com/garris/BackstopJS
- https://storybook.js.org/docs/writing-tests/visual-testing
- https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect
- https://developer.mozilla.org/en-US/docs/Web/API/Range/getClientRects
- https://developer.mozilla.org/en-US/docs/Web/API/Window/getComputedStyle
- https://developers.figma.com/docs/plugins/api/properties/TextNode-getstyledtextsegments/

## Research interpretation

External tools are used for principles, not copied wholesale:

- Playwright supports screenshot thresholds, CSS-pixel scaling, animation control,
  element screenshots and ARIA snapshots.
- Pixelmatch demonstrates why dense/windowed local diff is useful for compact regressions.
- BackstopJS reinforces same-dimension visual regression and also illustrates why a single
  mismatch percentage can miss small changes in very large images.
- Storybook emphasizes isolated visual states and reproducible baselines.
- DOM/Figma APIs support deterministic geometry and rich-text style-range inspection.
