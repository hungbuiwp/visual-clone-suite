# Slider, Mobile Overflow and Reordering V9.0

## Flickity

Do not globally force:

```css
.flickity-viewport { height: auto !important; }
```

Flatsome/Flickity relies on controlled viewport height in multiple contexts.

Repair slider height through:

- correct native Banner/Slide dimensions;
- aspect ratio / min-height where appropriate;
- correct initialized state;
- scoped fixes verified by actual computed geometry.

## Horizontal overflow

At every mobile target viewport:

```text
documentElement.scrollWidth <= viewport width + tolerance
```

If it fails, identify offenders by bounding boxes.

Do not automatically zero every `.row` negative margin globally.

## Reordering

Prefer:

1. correct logical DOM order;
2. native responsive UX Builder settings;
3. `order` on direct flex children when semantics remain correct.

`display: contents` is not a mandatory trick. Browser accessibility implementations can
remove the element itself from the accessibility tree, so use it only after an explicit
accessibility check and never as a casual reset for interactive/rich semantic wrappers.
