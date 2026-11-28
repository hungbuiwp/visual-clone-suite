# Breakpoint + State Matrix V10

Two screenshots (desktop/mobile) are not always enough.

Probe layout signatures across representative widths and record where topology changes.

Recommended candidate widths:

```text
1440, 1280, 1024, 900, 850, 768, 600, 550, 430, 390, 375
```

These are probe points, not universal CSS breakpoints.

For each width record:

- visible/hidden nodes;
- direct-child order;
- column count / row wrapping;
- root dimensions;
- critical controls;
- text line counts.

A breakpoint contract is about **behavioral transition**, not merely matching one endpoint.

Interactive components also need state dimensions:

```text
menu closed/open
FAQ collapsed/expanded
tab A/tab B
slider index 0/index N
hover/focus where visually material
```
