# Font Ground Truth V10

Computed `font-family` alone does not prove the expected font rendered.

For live Chromium references, prefer platform-font evidence from Chrome DevTools Protocol
where available.

Record:

- computed font-family stack;
- platform/PostScript font actually used;
- custom/local status;
- glyph counts;
- computed size/weight/style/line-height;
- styled runs and line rectangles.

If REF claims one family but browser falls back to another, clone the **rendered ground truth**
unless the user explicitly wants the intended design corrected.
