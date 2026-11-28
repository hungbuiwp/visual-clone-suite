# QA Methodology 8.2

## Core idea

No single visual score is sufficient for clone acceptance.

A large screenshot can have a high whole-image similarity while a tiny but important
button, icon, title span, product control or FAQ state is completely wrong. The QA engine
therefore uses **AND-gated evidence**.

## Raster gates

Recommended baseline evidence:

- exact dimensions;
- perceptual pixel mismatch;
- SSIM at full, 1/2 and 1/4 resolution;
- foreground-only mismatch;
- dense-window pixel diff;
- local 2x2 / 4x4 / 8x8 content tiles;
- edge mismatch and edge displacement;
- row/column foreground projection profiles;
- connected diff regions.

Dense-window diff is specifically intended to catch compact local regressions that occupy
too little of a large screenshot to move a global percentage materially.

## Structured gates

When the target is a live DOM:

- bounding boxes;
- computed CSS;
- child/component inventory;
- ARIA/accessible tree;
- interaction state;
- text-node style runs;
- pseudo-elements;
- repeated-item sequence;
- layout relation graph.

When the reference is Figma:

- exact node bounds;
- child order;
- fills/strokes/effects;
- styled text segments;
- component/instance structure where available.

When the reference is screenshot-only:

- do not invent hidden semantics;
- use visible geometry, text, icon/image crops, layout relations and explicit annotations.

## Acceptance

PASS is a conjunction, not an average:

```text
all required capture gates
AND all required raster gates
AND all required semantic/topology gates
AND all archetype gates
AND all critical micro-component gates
AND no hard fail
```
