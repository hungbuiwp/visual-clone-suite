# CSS Evidence Diff — QA V8.3

Use only when both REF and DEV are browser-rendered.

- authored source CSS is provenance, not selector architecture that DEV must copy;
- compare resolved properties only on confidently mapped nodes;
- structural failures must be repaired before cosmetic CSS;
- include ancestor variables and meaningful pseudo-elements;
- use separate evidence snapshots for breakpoints and interaction states;
- a generated CSS patch cannot override any raster, semantic, topology or state FAIL.

Property families:

```text
layout: display position width/height min/max margin padding flex grid gap align justify overflow aspect-ratio
type: font-family size weight style line-height letter-spacing alignment decoration
paint: color background border radius shadow opacity filter
media: object-fit object-position background-size/background-position
micro: transform content vertical-align z-index visibility
```
