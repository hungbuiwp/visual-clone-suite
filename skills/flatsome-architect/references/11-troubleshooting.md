# Troubleshooting workflow

The official docs have a dedicated Troubleshooting category. For clone work, use this
order before patching CSS blindly:

```text
1. verify theme/plugin version
2. clear caches
3. confirm correct page/template/block is being edited
4. confirm fonts and assets loaded
5. check browser console/network
6. inspect actual generated DOM/classes
7. disable conflicting optimization/cache behavior if necessary
8. verify Woo/plugin hooks and dynamic content
9. only then patch implementation
```

Common clone-specific causes:

- editing a UX Block while the page points to another Block;
- wrong page template;
- old cached shortcode/CSS;
- hidden responsive option overriding desktop value;
- fallback font changing wraps/heights;
- full-width vs container Row mismatch;
- Row padding applied to `.col-inner` rather than expected outer grid;
- wrong image size/object position;
- sticky/header overlay contaminating QA capture;
- custom product layout omitting hook-based plugin content.

When a shortcode renders incorrectly, compare it with Builder-generated markup from the
same installed Flatsome version instead of relying on memory.
