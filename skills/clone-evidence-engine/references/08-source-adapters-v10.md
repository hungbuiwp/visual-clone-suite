# Source Adapters V10

## Live site

Use:

- deterministic screenshot;
- DOM/ARIA;
- computed style;
- matched authored CSS;
- CSS variables;
- actual platform fonts;
- media/assets;
- interaction state.

## Figma

Use:

- rendered frame/prototype as visual truth;
- exact node bounds;
- fills/strokes/effects;
- component/instance structure when available;
- styled text segments including font size/name/weight/style, line height, letter spacing,
  fills, list/paragraph settings and OpenType features where relevant.

## Screenshot only

Use only visible evidence.

Do not invent hidden DOM semantics, font file identity, hover behavior or responsive rules from
one raster unless the user supplies them.
