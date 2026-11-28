# Source Verification & Corrections V9.0

The supplied Flatsome Architect notes were reviewed against Flatsome 3.20.9 source and
official documentation.

## Accepted / strengthened

- native-first UX Builder structure;
- zero **raw** DIV authoring as default;
- scoped CSS isolation;
- `.col` default bottom padding can affect pixel parity;
- protect `fl-icons`;
- do not hide missing data with CSS;
- do not blanket-force Flickity viewport height;
- mobile overflow as hard failure;
- root-cause fixing over patch accumulation.

## Corrected

### "Zero DIV"

Native Flatsome shortcodes themselves render DIVs. The policy is therefore:

```text
zero developer-authored raw DIV trees in Builder content
```

not literal zero DIV in final DOM.

### Accordion shortcode

Verified runtime tag:

```text
[accordion-item]
```

not `[accordion_item]`.

### blog_posts as CPT query

In verified 3.20.9 source:

```text
posts = number of posts
post_type = post
```

So `[blog_posts posts="doctor"]` is not a generic CPT query.

### Clearfix gap claim

Verified generic clearfix:

```text
.row:after
```

No generic `.col-inner:before/after` clearfix was found in supplied 3.20.9 CSS.

Do not attribute an arbitrary 12px gap to these pseudo-elements without measuring it.

### Full-width template

`page-blank.php` is useful to remove the default page wrapper, but is not mandatory for
every full-width section.

### Mobile negative margins

Negative row margins are context-dependent. Fix actual offenders, not every `.row`.

### display: contents

Not a mandatory mobile reordering mechanism; accessibility implementations can alter the
accessibility tree.

### wp_update_post

KSES behavior depends on capability/execution context. Direct SQL is not the default fix.

### Visual thresholds

Loose values such as SSIM 0.73 / pixel mismatch 12% are not adopted as universal
pixel-perfect PASS thresholds. Explicit volatile-region handling is safer.
