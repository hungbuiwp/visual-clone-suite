# Detector → Repair Matrix

| Failure | Detection | First repair target |
|---|---|---|
| crop contamination | selector capture / boundary diff | capture selector/state |
| layout shift | geometry / projection / layout graph | parent container |
| missing icon/image | primitive inventory | markup/asset |
| wrong wrapper | semantic tree + style fingerprint | component architecture |
| wrong item count | repeated inventory | data/markup |
| wrong item order | signatures + layout graph | data/DOM order |
| text wrap | run rects + OCR/geometry | font/container width |
| color/italic run | semantic style runs | span/style |
| wrong asset | asset fingerprint | source URL/data |
| wrong crop | feature/crop comparison | object-fit/position |
| wrong FAQ state | ARIA/state + answer bbox | state logic |
| wrong field inventory | controls | form markup |
| wrong button | crop/style fingerprint | component CSS/markup |
| wrong connector | skeleton/edge | SVG/background/component |
| no effect patch | before/after delta | abandon hypothesis |
| critical regression | regression matrix | rollback |
