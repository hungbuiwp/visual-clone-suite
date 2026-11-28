# Route + Template Matrix V10

For multi-page clones, avoid treating every page as independent.

Build a route matrix:

```text
URL
page type
header variant
footer variant
template
shared UX Blocks
content source
critical sections
reference states
```

Infer reusable families:

- home;
- page;
- blog/archive;
- single post;
- CPT archive/single;
- shop/category;
- product;
- utility/contact.

A global component should be repaired once at its owner layer, then regression-tested across
all dependent routes.
