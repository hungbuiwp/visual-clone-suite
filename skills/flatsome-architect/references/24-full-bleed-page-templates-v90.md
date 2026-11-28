# Full-Bleed + Page Template Strategy V9.0

Verified source:

- `page-blank.php` is named **Page - Full Width**;
- default `page.php` wraps content in `.page-wrapper > .row-main > .col > .col-inner`;
- native `.row-full-width` removes the standard max-width cap.

Therefore:

```text
Page - Full Width is useful when the default page wrapper interferes with the entire page.
```

It is **not mandatory** for every single full-width section.

Decision:

1. inspect the target page template;
2. inspect the outer wrapper geometry;
3. use Section/Row native full-width options;
4. switch to Page - Full Width when the page-level wrapper is the actual constraint.

Never change template merely because a section is slightly narrow.
