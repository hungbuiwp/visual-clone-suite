# WordPress Forms + Content Safety V9.0

## wpautop

`wpautop()` can convert line breaks to paragraphs and `<br>` tags. It can therefore affect
hand-authored form-like markup.

Do not respond by globally removing `wpautop` unless the entire site requires it.

For Contact Form 7, prefer the plugin's shortcode/native form definition rather than placing
raw `<input>` markup in page content.

## wp_update_post / KSES correction

It is incorrect to say that `wp_update_post()` always destroys form tags.

WordPress sanitization/KSES depends on execution context and user capabilities such as
`unfiltered_html`.

Do **not** adopt direct SQL writes as a general workaround: they bypass WordPress hooks,
sanitization, revisions and cache lifecycle.

Preferred order:

1. plugin-specific API/meta;
2. WordPress post APIs under the correct authenticated capability context;
3. carefully scoped low-level DB work only for exceptional migrations with explicit cache/
   hook/revision handling.

Security/correctness wins over avoiding KSES.
