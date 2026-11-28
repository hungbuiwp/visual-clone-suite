---
trigger: model_decision
description: "Apply when converting a reference (live site, screenshot, Figma) into Flatsome UX Builder content, or when authoring/reviewing UX Builder content: use the converter + blueprint, native elements only, and the UX Builder linter as a hard gate."
---

# Flatsome native structure (enforced)

- Structure is produced by `skills/flatsome-architect/scripts/ref_to_flatsome.py`
  (`analyze` for live REF, `emit` from a hand-written `blueprint.json` for screenshots/Figma).
  Do not hand-type section/row/col/card structure.
- `lint_ux_builder.py --blueprint blueprint.json` must report 0 errors before saving, and
  again on the saved `post_content`. A lint error is a FAIL, not a style note.
- CẤM: `<div>`, `<section>`, `<img>`, `<button>`, `<form>`, `<svg>`, `<style>`, `<script>`,
  `<iframe>` trong nội dung UX Builder; `<a class="button">`; section lồng section; mỗi card
  một section; `[row]` trong `[col]` (phải là `[row_inner]`).
- BẮT BUỘC: icon + tiêu đề + mô tả = `[featured_box]` (Icon Box); ảnh + tiêu đề = `[ux_image_box]`
  (Image Box); nút = `[button]`; chữ đè ảnh = `[ux_banner]` + `[text_box]`; nhóm nút/icon cùng dòng
  = `[ux_stack]`; khung card = thuộc tính của `[col]`; danh sách bài viết/sản phẩm = `[blog_posts]`
  / `[ux_products]`.
- Native shortcodes render their own DIVs — that is fine; only developer-authored raw HTML is banned.
- `[ux_html]` is allowed only with `<!-- vcs-exception: reason -->` when no native element exists.
