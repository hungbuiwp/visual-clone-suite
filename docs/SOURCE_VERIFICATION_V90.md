# Source Verification V9.0

V9 incorporates the supplied Flatsome Architect field notes, but separates:

```text
FIELD EXPERIENCE
from
SOURCE-VERIFIED FLATSOME FACT
```

Verified against:

- supplied Flatsome 3.20.9 source archive;
- official UX Themes documentation;
- WordPress developer documentation;
- current browser accessibility guidance for `display: contents`.

Key corrections:

1. Zero-DIV is implemented as **zero raw developer DIV wrappers in Builder content**,
   because native Flatsome components themselves render DIVs.
2. Runtime accordion child shortcode is `[accordion-item]`, not `[accordion_item]`.
3. `blog_posts posts=` is a count in 3.20.9 and its normal query uses `post_type=post`;
   it is not a generic CPT loop.
4. `.col { padding-bottom:30px }` is verified, but context-specific row variants override it.
5. negative `-15px` row margins are verified in specific nested/container contexts; do not
   globally zero every row.
6. generic `.row:after` clearfix is verified; a generic `.col-inner:before/after` clearfix
   was not found in the supplied 3.20.9 CSS.
7. `page-blank.php` is Page - Full Width and useful when default page wrappers interfere,
   but not mandatory for every full-width section.
8. `display: contents` is not a universal reordering solution because current browser
   implementations can alter the accessibility tree.
9. WordPress KSES behavior around post updates depends on capability/execution context;
   direct DB writes are not a general safe workaround.
10. loose whole-page thresholds such as SSIM 0.73 / pixel mismatch 12% are not promoted to
    pixel-perfect PASS criteria. Dynamic regions should be declared explicitly.
