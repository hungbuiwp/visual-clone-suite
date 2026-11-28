# Section / Row / Column / Stack

## Section

In the verified 3.20.9 runtime, a Section renders as a semantic `<section>` with a
background layer and a relative content layer. Its native feature set includes:

- background image/color and overlay;
- background position/size;
- parallax/effects;
- video background;
- dark text mode;
- mask;
- responsive padding and height;
- bottom margin;
- top/bottom shape dividers;
- border controls;
- sticky-section behavior;
- visibility controls.

Use Section for full-width visual bands, backgrounds, vertical page grouping and
section-level spacing. Do not use Section as a substitute for every card/container.

## Row

UX Builder declares Row as a nested Layout container and restricts its direct Builder
children to Columns. Verified native controls include:

- column spacing: normal / small / large / collapse;
- column style: normal / divided / dashed / solid;
- container / full-width / custom width;
- vertical alignment: top / equal / middle / bottom;
- horizontal alignment: left / center / right;
- column background/radius and row depth;
- row/column padding controls.

Useful canonical patterns from the bundled presets include 1, 2, 3 and 4 columns,
large-left/large-right, full-width collapse rows and media-left/media-right layouts.

## Column

Column requires a Row. The runtime uses the familiar 12-column model and emits
responsive classes such as `large-*`, `medium-*`, `small-*` plus a `.col-inner`.
A Column can carry responsive padding/margin/max-width, background, radius, border,
shadow, text alignment/color, sticky behavior, animation and parallax.

For clone work, treat `.col` geometry and `.col-inner` visual styling as distinct
layers: many Flatsome settings apply to `.col-inner` rather than the outer grid cell.

## Stack

`ux_stack` is a linear layout primitive with responsive direction, distribution,
alignment and gap. Use it for button groups, icon/text rows, inline feature lists,
small navigation-like groups and other flex-style arrangements inside page layout.

Do not use Row/Col for every tiny horizontal group. Conversely, do not replace the
main page grid with Stack when the design is naturally a 12-column layout.

## Practical decision

```text
full-width section background → Section
major page grid             → Row + Col
small linear group          → Stack
background-led hero/promo   → Banner + Text Box OR Section+Row, whichever matches
image + text card           → Image Box when its generated structure fits
reusable injected content   → UX Block
```
