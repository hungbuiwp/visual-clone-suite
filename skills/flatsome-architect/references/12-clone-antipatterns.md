# Clone anti-patterns

Avoid these recurring mistakes:

- raw `<div>` for everything;
- Section → arbitrary HTML grid when Row/Col is a better match;
- deeply nested Rows solely to create tiny inline groups that Stack can handle;
- absolute positioning used to conceal wrong grid geometry;
- hard-coded fixed heights where the reference is content-driven;
- duplicate UX Blocks for one-off sections;
- static HTML replicas of WooCommerce product cards;
- editing parent theme files;
- enormous global Custom CSS without project scoping;
- desktop-only layout followed by emergency mobile overrides;
- copying shortcode attributes from a different Flatsome version without checking;
- assuming a same-name native element will visually match without inspecting its DOM;
- ignoring Header Builder/menu architecture and rebuilding navigation in the page body;
- removing Woo hooks from a custom product layout without checking plugin dependencies;
- using CSS patches after two high-confidence attempts show the markup architecture is wrong.

Preferred escalation:

```text
native option
→ correct native element combination
→ scoped CSS
→ child-theme/template/hook customization
→ custom markup/component only when necessary
```
