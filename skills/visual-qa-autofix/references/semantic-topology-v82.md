# Semantic + Topology QA 8.2

## Accessibility/ARIA snapshot

Use browser accessibility structure to verify:

- roles;
- accessible names;
- heading levels;
- list/listitem structure;
- button/link/control types;
- checked/disabled/expanded/pressed/selected states;
- semantic order.

ARIA snapshot does not replace visual QA, but it is strong evidence for structural/state mismatches.

## Layout relation graph

For critical nodes record:

- left_of / right_of;
- above / below;
- same_row / same_column;
- aligned edges;
- centered relationships;
- contained_by;
- overlap;
- equal-size relationships.

A page can have similar occupied area while having the wrong relation graph.

## Text-run geometry

For critical rich text:

- walk leaf text nodes;
- capture computed style;
- use DOM `Range.getClientRects()` to get per-run line rectangles;
- compare color, weight, italic/oblique, decoration, size, family, line height and positions.

A title with one blue italic phrase is not equivalent to a one-color normal title.

## Pseudo-elements

Inspect `::before`, `::after` and `::marker` using computed styles for critical generated UI.
