# V9 Hard Gates

The "8 Hard Gates" concept is retained, but thresholds are calibrated to avoid false PASS.

## Gate 1 — Capture integrity / dimensions

For section crops:

```text
Δwidth = 0
Δheight = 0
```

For deterministic full-page captures a tiny explicit height tolerance may be configured,
but hidden auto-resizing is forbidden.

## Gate 2 — Global structural similarity

Default strict profile remains high (around 0.95 SSIM for stable reference regions).

A value such as `0.73` is too permissive for a "pixel-perfect" PASS by itself.

For dynamic web regions, declare/mask volatility explicitly rather than weakening the
whole-page threshold.

## Gate 3 — Pixel mismatch

Stable Figma/live regions use a strict mismatch budget around 3–4% by default.

Do not use a blanket 12% mismatch allowance to authorize final PASS.

## Gate 4 — Edge mismatch

Structural edge mismatch remains a hard gate. Default profile: <= ~5–6%, plus local edge
checks.

## Gate 5 — Font family parity

For live REF→DEV, compare computed font families on critical text nodes.

For Figma, compare source font metadata where available.

## Gate 6 — Typography size + wrap

Critical titles/body runs:

- font-size tolerance about 0.5px;
- line-height tolerance about 1px;
- exact line count/wrap for designated headings;
- styled runs must preserve weight/italic/color.

## Gate 7 — Header geometry

If the tested crop/page contains a header, critical header layers and total height must
match within the configured tight tolerance.

## Gate 8 — Mobile overflow

At target mobile viewport:

```text
scrollWidth <= clientWidth + 1px
```

No unexplained horizontal overflow.

## Additional gates still apply

These eight are not the entire QA system. V9 still requires:

- semantic/state;
- topology;
- asset identity/crop;
- repeated items;
- micro-components;
- archetype-specific gates;
- PASS certificate.
