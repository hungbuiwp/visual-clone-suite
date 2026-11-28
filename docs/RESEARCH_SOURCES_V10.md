# V10 Research Sources

Reviewed during the V10 upgrade.

## Antigravity

- https://www.antigravity.google/docs/plugins
- https://www.antigravity.google/docs/subagents/
- https://www.antigravity.google/docs/hooks
- https://antigravity.google/changelog

Important current points:

- plugins package skills, subagents, rules, MCP definitions and hooks;
- plugin manifest remains the minimal official schema with name/description;
- PreToolUse hooks can return allow/deny/ask/force_ask;
- Stop hooks can force the execution loop to continue;
- current docs warn that misspelled custom-subagent tool names can cause hangs.

## Playwright

- https://playwright.dev/docs/test-snapshots
- https://playwright.dev/docs/aria-snapshots
- https://playwright.dev/docs/api/class-page
- https://playwright.dev/docs/api/class-locator

V10 uses the following principles:

- visual baselines must be generated and tested in the same rendering environment;
- CSS-pixel screenshot scale improves deterministic geometry;
- animation/caret controls improve stable capture;
- stylePath/masking should be used only for declared volatile content;
- ARIA snapshots provide structured semantic/state evidence;
- locator `ariaSnapshotJSON` can include bounding boxes in newer Playwright versions.

## Chrome DevTools Protocol

- https://chromedevtools.github.io/devtools-protocol/tot/CSS/

V10 specifically incorporates platform-font evidence through `CSS.getPlatformFontsForNode`
and retains matched/computed CSS evidence.

## Figma

- https://developers.figma.com/docs/plugins/api/properties/TextNode-getstyledtextsegments/

The current API can expose mixed styled text segments including font size/name/weight/style,
line height, letter spacing, fills, list/paragraph properties and OpenType features.

## Flatsome / WordPress

V10 retains the source-verified V9 architecture and official UX Themes/WordPress references.
