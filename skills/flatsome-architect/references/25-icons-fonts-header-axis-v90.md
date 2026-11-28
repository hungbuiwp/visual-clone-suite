# Icons, Fonts and Header Alignment V9.0

## fl-icons preservation

Source CSS uses `font-family: fl-icons !important` on Flatsome icon selectors.

Never use:

```css
* { font-family: MyFont !important; }
```

That can break icon fonts and other controls.

Apply custom fonts to typography targets, not universal selectors.

## Shared header axis

The field-note pattern "logo column width equals category/menu rail width" is useful only
when the reference proves a shared X alignment axis.

V9 workflow:

```text
measure REF x-origins
→ detect repeated alignment axis
→ size Header Builder regions to reproduce it
```

Do not force both widths to 230px merely because another project used 230px.
