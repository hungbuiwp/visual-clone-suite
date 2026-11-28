# 37 — REF → Flatsome UX Builder conversion (v11, mandatory)

Agents kept producing raw `<div>` trees, a `[section]` per card or nested sections, and
hand-built cards instead of **Icon Box** (`[featured_box]`) / **Image Box** (`[ux_image_box]`).
v11 moves the element choice into code. You do not hand-author shortcode structure any more.

```text
live REF  → ref_to_flatsome.py analyze  → blueprint.json + ux-builder.txt
image/Figma REF → YOU write blueprint.json (this file) → ref_to_flatsome.py emit
→ upload assets → ref_to_flatsome.py assets → lint_ux_builder.py --blueprint → save
→ section_parity.py (+ --fix) → gatekeeper.py
```

`$FA` = `%USERPROFILE%\.gemini\config\plugins\visual-clone-suite\skills\flatsome-architect\scripts`

## 1. Commands

```powershell
# whole page: one [section] per full-width band
python "$FA\ref_to_flatsome.py" analyze --ref-url "https://ref.com/" --ref-selector "main" --split-sections --out ".visual-clone\convert\home"
# one section
python "$FA\ref_to_flatsome.py" analyze --ref-url "https://ref.com/" --ref-selector "#why-us" --section-class clone-why --out ".visual-clone\convert\why"
# screenshot / Figma: write blueprint.json by hand, then
python "$FA\ref_to_flatsome.py" emit --blueprint ".visual-clone\convert\why\blueprint.json" --out ".visual-clone\convert\why\ux-builder.txt"
# media: wp media import <file|url> --porcelain  -> id ; put {"key": id} in ids.json
python "$FA\ref_to_flatsome.py" assets --shortcode ".visual-clone\convert\why\ux-builder.txt" --ids ids.json
# gate before saving (and again on the saved post_content: wp post get ID --field=post_content)
python "$FA\lint_ux_builder.py" --file ".visual-clone\convert\why\ux-builder-final.txt" --blueprint ".visual-clone\convert\why\blueprint.json"
```

`analyze` reads REF at 1440 and 375 (add `768x1024` for tablet) and writes responsive spans
(`span__sm`, `span__md`) itself. Read `conversion-notes.md`: fonts, forms (CF7), icon fonts,
slider options and padding residuals are listed there.

You MAY edit `blueprint.json` when a detection is wrong (then re-`emit`). You may NOT edit
the emitted shortcode into raw HTML. Lint must PASS with `--blueprint`.

## 2. Section segmentation

- A `[section]` = one **full-width visual band** (its own background, or a clear vertical block
  of the page). Never one section per card/heading. Never a section inside section/row/col.
- Content width inside a band = `[row width="custom" custom_width="<content + gap>px"]`
  (or `width="full-width"` when content touches both edges).
- Hero/promo whose copy sits **over** an image → `[section padding="0px"]` + `[ux_banner]` +
  `[text_box]`, not rows with a 180px padding.
- Section class `clone-<name>` always (QA selector).

## 3. Recognition table (use for screenshots; the analyzer applies the same rules)

| You see in REF | Flatsome element | Key attributes (3.20.x source-verified) |
|---|---|---|
| full-width band / bg colour / bg image | `[section]` | `class bg_color bg bg_pos padding padding__sm dark` |
| N items side by side | `[row]` + N `[col]` | `span` = round(item+gap / content+gap × 12), `span__sm`, `span__md`, `style` (collapse <4px gap, xsmall <10, small <25, default ~30, large ≥45), `v_align equal/middle/bottom`, `h_align` |
| grid that wraps (2×2, 4×2) | ONE `[row]`, cols wrap | spans sum >12 is correct here |
| row inside a column | `[row_inner]`/`[col_inner]` (then `_1`, `_2`) | emitter names nesting automatically |
| card = coloured/shadowed box around content | the **column itself** | `bg_color bg_radius depth(1-5) padding border border_color` (applies to `.col-inner`) |
| small icon (≤160px) + heading + text (+button) | `[featured_box]` **Icon Box** | `img img_width pos=top/left/center inline_svg icon_border icon_color link`; heading/text/button go inside |
| photo (≥60% card width) + heading/text | `[ux_image_box]` **Image Box** | `img text_pos=bottom` / `style=overlay text_pos=middle` / `style=vertical`, `image_height="60%"`, `text_padding text_align text_bg depth link` |
| large unpainted photo next to text | `[row]` 2 cols: `[ux_image]` + text | NOT an image box |
| button / CTA (painted link, ≤45 chars) | `[button]` | `text link style=outline/link radius padding letter_case=lowercase (no uppercase) color=white` |
| buttons/icons inline in one line | `[ux_stack]` | `direction=row gap(rem) distribute=start/center/end align` |
| copy over background image | `[ux_banner]` + `[text_box]` | banner `height height__sm bg bg_pos bg_overlay`; text_box `width position_x position_y text_align text_color=light/dark` (+`__sm`) |
| single image | `[ux_image]` | `id width(% of column) height="56.25%" link` |
| thin line | `[divider]` | `width height color align` |
| FAQ / collapsible | `[accordion]` + `[accordion-item title]` | hyphen! `auto_open` |
| tabs | `[tabgroup]` + `[tab title]` | `style nav_style align` |
| carousel of cards/images | `[ux_slider]` (products: `[ux_products type="slider"]`) | `slide_width bullets arrows nav_style auto_slide` |
| social icons | `[follow]` | `style facebook instagram youtube tiktok ...` |
| form | `[contact-form-7 id]` | create the CF7 form with the listed fields |
| YouTube/Vimeo | `[ux_video]` | `url height` |
| map / third-party widget | `[ux_html]` + `<!-- vcs-exception: reason -->` | the ONLY allowed raw HTML |
| heading / paragraph / list | plain `<h2>` `<p>` `<ul>` (Text element) | only `text-align`/`color` inline styles |

Decision order when two fit: native element whose generated DOM matches → Row/Col
composition → scoped CSS → documented `[ux_html]` exception.

## 4. Blueprint schema (for screenshot / Figma REFs)

See `blueprint-screenshot-example.json`. Node types:

```text
page{sections[]} · section{attrs,children[]} · row{attrs,cols[{attrs,children[]}]}
text{html} · button{attrs} · image{attrs} · featured_box{attrs,children} · image_box{attrs,children}
banner{attrs,children:[text_box{attrs,children}]} · stack{attrs,children} · slider{attrs,children}
accordion{attrs,items[{title,html}]} · tabs{attrs,items[{title,html}]} · divider · gap · video
follow · form{fields} · html{html,reason}   (images: "{{asset:key}}" placeholders)
```

Put `expected_counts` in the blueprint (how many featured_box, image_box, button, section…
the screenshot shows). The linter fails the content if any native element went missing.

Measure the screenshot before writing attributes: card width/gap → spans and row style,
icon pixel size → `img_width`, photo h/w → `image_height`, band top padding → `padding`.
Exact residual spacing/typography is then repaired by `section_parity.py --fix`.

## 5. Mistakes the linter rejects

| Code | Meaning | Fix |
|---|---|---|
| RAW_DIV / RAW_IMG / RAW_SVG / RAW_BUTTON / RAW_FORM | raw HTML structure | the native element in §3 |
| LINK_AS_BUTTON / CTA_AS_TEXT_LINK | CTA written as `<a>` | `[button]` |
| HAND_BUILT_CARDS | image + heading per column by hand | `[ux_image_box]` / `[featured_box]` |
| NESTED_SECTION / SECTION_PER_ITEM | sections misused | one section per band |
| ROW_NESTING_NAME / NON_COL_IN_ROW / COL_OUTSIDE_ROW | grid nesting wrong | row→col→row_inner→col_inner |
| UX_HTML_WITHOUT_EXCEPTION | `[ux_html]` as escape hatch | native element or documented reason |
| BLUEPRINT_MISMATCH | native element count lower than REF | restore the native elements |
