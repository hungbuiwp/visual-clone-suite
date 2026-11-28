# Flatsome CSS Defaults — Source-Verified 3.20.9

These are observations, not blanket reset instructions.

## Column bottom padding

The shipped CSS contains:

```text
.col { padding-bottom: 30px; }
```

Other row styles and contexts can override it.

Rule:

```text
measure computed padding first
→ override only inside the clone section if REF requires it
```

Do not globally zero every `.col`.

## Nested row negative margins

The shipped CSS includes context-dependent rules equivalent to:

```text
.container .row:not(.row-collapse),
.lightbox-content .row:not(.row-collapse),
.row .gallery,
.row .row:not(.row-collapse) {
  margin-left: -15px;
  margin-right: -15px;
}
```

This is not proof that every mobile `.row` needs a reset.

If mobile overflows:

```text
locate the actual overflowing element
→ inspect computed margin/width
→ fix only the responsible scoped container
```

## Clearfix

Verified source contains:

```text
.row:after { clear: both; content: ""; display: table; }
```

The supplied source does **not** show an equivalent generic `.col-inner:before/after`
clearfix rule.

An empty `display:table` clearfix should not be blamed for an arbitrary 12px gap without
measurement.

Never globally disable `row::after` just to chase unexplained spacing.

## Widths

3.20.9 source includes a 1080px default max-width for standard `.row`/container and
`.row-full-width { max-width: 100% !important; }`.

Measure the actual runtime because theme options/custom CSS can change these values.
