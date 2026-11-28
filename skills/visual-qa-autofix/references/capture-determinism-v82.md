# Capture Determinism 8.2

Before comparing pixels, make the capture trustworthy.

## Required

- same browser engine/version for REF and DEV when both are browser-rendered;
- same viewport and device scale;
- `scale: css` for reproducible CSS-pixel screenshots;
- animations/transitions disabled;
- caret hidden;
- mouse moved away from hover-sensitive UI;
- fonts fully ready;
- images/lazy images loaded;
- fixed interaction state;
- exact selector/section screenshot when possible;
- no one-sided sticky/floating overlays;
- no automatic resize/warp of ACTUAL.

Browser rendering can vary by OS/browser/hardware/headless mode. Treat an environment
change as a capture change, not a design change.

## Dynamic content

Only neutralize content that is explicitly declared volatile (clock, ad, rotating random
content). Do not mask a region merely because it fails QA.

## Crop integrity

Header/footer/neighboring-section leakage is a hard failure. If REF is a section crop,
DEV must be the same section crop.
