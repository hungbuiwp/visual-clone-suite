# Responsive behavior

## Verified UX Builder breakpoints in source snapshot 3.20.9

The Builder source registers:

```text
sm = 550   (Mobile)
md = 850   (Tablet)
lg = 1000  (Desktop)
default editor breakpoint = lg
```

These are Builder breakpoint registrations in the supplied 3.20.9 source snapshot.
When cloning an existing site, inspect the installed version and rendered CSS before
assuming identical behavior.

## Responsive attribute pattern

Many Flatsome options support suffixes such as:

```text
property
property__md
property__sm
```

Examples seen in the runtime include Column span/padding/margin/max-width, Section
padding/height/overlay/divider sizes, Stack direction/alignment/gap, Slider sizes and
many position controls.

## Clone rules

- Define desktop geometry from the reference, then explicitly validate tablet/mobile.
- Use native responsive options before writing media-query overrides.
- Do not rely on desktop `span` alone when the reference clearly changes column count.
- Verify line wrapping, image crop, visibility, ordering and controls at each supplied reference width.
- When no intermediate reference exists, preserve invariants: no overflow, no overlap,
  readable text, reasonable column widths and stable content order.
- Header responsive behavior is handled through Header Builder/menu architecture, not
  by assuming body-page breakpoints alone.
