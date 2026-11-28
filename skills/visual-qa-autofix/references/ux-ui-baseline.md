# UX/UI baseline — defects that are wrong on every site

A clone can match REF and still look broken because DEV adds defects of its own: text touching the
screen edge, a heading jammed inside its pill, one word alone on the last line, a rounded box whose
border is cut at the edge of the screen. These rules apply to **every** site and section. They are not
tied to any component or brand.

Policy:

- `section_parity.py` measures these on DEV at every viewport. The `ux_hygiene` gate fails on them.
- `--fix` writes the CSS automatically, and the injection loop verifies it.
- The only exception is REF having the same defect on the same text (live REF, measured the same way).
  That is treated as intended and skipped. It is rare.
- A value measured on REF for the same element (for example REF padding 18px) always wins over the
  generic hygiene value.

## Measured and fixed automatically (`ux_hygiene`)

| Type | Rule | Automatic fix |
|---|---|---|
| `edge` | text ≥ 10px from the screen edge (mobile gutter 15px) | `padding-inline` on the Flatsome column (`.col-inner`, text box, banner inner) that shares the text edge; otherwise on the text block |
| `tight` | text inside its own painted box (button, pill, badge, banner box): horizontal inset ≥ max(8px, 0.5em), vertical inset ≥ max(4px, 0.25em) | `padding-inline` / `padding-block` on that box |
| `box_edge` | a rounded / bordered / shadowed box must not touch the screen edge (its corner or border gets cut) | `margin-inline: 15px` + `max-width: calc(100% - 30px)`; skipped when the column already gets a gutter |
| `orphan` | the last line of a heading / paragraph must not hold one single word | `text-wrap: balance` for headings and texts of ≤ 4 lines; `text-wrap: pretty` for longer paragraphs |
| `justify` | no justified text in columns narrower than ~560px (uneven gaps between words) | `text-align: left` |
| `spill` (high) | content must stay inside its box: text / buttons / inputs crossing the bottom (or top) of a fixed-height section or banner run into the next section | the too-short box: `height: auto` + `min-height: <designed height>` + `max-height: none`; an absolutely placed content layer (Flatsome banner inner) gets `position: relative` and the box `padding-top: 0` |
| `overlap` (high) | no text or control (button, input, pill) drawn over other text or controls, inside the section or across sections | usually solved by the `spill` fix; otherwise a manual action (fixed height, negative margin, absolute positioning) |
| `small_text` | body text ≥ 12px (mobile body ideally 14–16px) | `font-size: 13px` (REF value wins) |
| `line_height` | multi-line body text with line-height ≥ 1.2 (ideally 1.4–1.6) | `line-height: 1.5` |

Intermediate widths (`--sweep`, e.g. 600/768px, where gutters usually disappear) are measured too.
REF is measured at the same widths (stored as `ref-sweep.json` with the locked REF). With `--fix`, a CSS
fix scoped to the matching Flatsome breakpoint is generated, then verified by re-running the sweep on
DEV with the patch. It is appended to `verified-patch.css` only when the defects drop and nothing new
breaks.

Paired sides are written as one rule (`padding-inline`, `padding-block`, `margin-inline`), so the
prune step never leaves a gutter on one side only.

## Measured elsewhere

| Where | Rule |
|---|---|
| `quality` gate | real font loaded (no fallback font); image not upscaled > ×1.25; image not stretched; contrast not worse than REF (WCAG 4.5:1 normal, 3:1 large text) |
| responsive sweep (1280/1024/768/414) | no horizontal overflow, nothing outside the screen, no overlapping / clipped text, no distorted images, no tiny text, tap targets |
| hover | link / button hover matches REF |

## Checklist for the agent (not measurable from a screenshot — check by hand when building)

- Touch targets ≥ 44×44 px (Apple) / 48×48 px (Material); WCAG 2.2 minimum 24×24 px. Leave ≥ 8px between
  targets.
- Spacing on a scale (4/8/16/24/32…). Related items sit close together, separate groups further apart. The
  same role gets the same gap.
- Line length 45–75 characters for paragraphs (max-width about 65ch on desktop).
- Same role, same typography (all card titles alike). Headings visibly larger than body text.
- Every control has hover, focus-visible, active and disabled states. The keyboard focus ring stays visible.
- Images: correct aspect ratio, responsive `srcset`, alt text, no layout shift (width/height or
  aspect-ratio set).
- Inputs: the right mobile keyboard (`type="tel"`, `email`, `number`).
- Font stack ends with a generic fallback (`…, Arial, sans-serif`), and the Vietnamese subset is loaded.
- Long / short / missing content does not break the layout (long names, missing image, one item, many
  items).
- Forms show success and error states. Modals close with ESC.

## Flatsome specifics

- Column gutter comes from `.col` padding (15px). `row-collapse`, `padding="0"` on Col, or a custom
  `.col-inner{padding:0}` removes it: that is the usual cause of `edge` on mobile.
- Pill / badge headings: put the padding on the element that carries the background (Text box
  padding, Button padding, or a class on the heading). Never use `line-height` to fake height.
- Prefer element settings (Col padding, Text Box padding, Button size) when they exist. CSS from the
  patch goes to the child theme, scoped to the section class, inside Flatsome breakpoints.
