---
trigger: model_decision
description: "Apply fail-closed visual QA and the detect-diagnose-fix-retest loop whenever validating or repairing visual parity of a cloned section/page against a reference (live site, Figma, screenshot)."
---

# QA Autofix Rules v11

- Khi REF là website: đọc CSS trong browser chứ không chỉ chụp ảnh. Mục "CSS evidence" trong
  parity-report cho biết rule thắng ở REF và ở DEV của từng thuộc tính lệch. Sửa tại nguồn (setting UX
  Builder, rule theme/plugin), dùng lại giá trị gốc của REF (%, em, clamp, media) khi phù hợp.
- Parity is MEASURED, never judged by eye. The only measuring tool is
  `skills/visual-qa-autofix/scripts/section_parity.py`; the only PASS authority is
  `gatekeeper.py` → `qa-pass-certificate.json`.
- CẤM kết luận "giống" / "PASS" bằng cách nhìn ảnh REF và DEV (look-alike bias). Nếu script
  không chạy được thì trạng thái là BLOCKED kèm lý do, không phải PASS.
- Mục tiêu vòng lặp: phát hiện → sửa → phát hiện lại → sửa … cho đến khi REF và DEV không
  phân biệt được bằng mắt thường (không cần giống 100% pixel vì font/renderer khác nhau).
  Gate `visual` (image_diff) đo đúng điều đó: khoảng cách, chữ (cỡ, đậm, màu, xuống dòng,
  căn lề), họa tiết/icon thiếu, nền, crop. Một FAIL của gate `visual` là FAIL thật.
- Khi người dùng gửi 2 ảnh và nói "khác nhau" → chạy `image_diff.py --ref --dev --profile screenshot`, đọc
  mục **Main differences** trước rồi sửa theo findings (ảnh chụp cả cửa sổ trình duyệt vẫn dùng được); nếu tool không bắt được mà mắt thấy, thêm cặp ảnh vào `selftest/known-bad-corpus`.
- Cả trang: chạy `page_parity.py` (ghép section REF↔DEV, báo section thiếu/thừa, khóa REF, ghi
  lịch sử từng lần chạy). Section bị STALLED (3 lần không giảm lỗi) → nếu đã áp patch mà lỗi
  vẫn lặp lại thì đổi element/dựng lại, không chồng thêm CSS.
- Section đè section / nội dung tràn khỏi khung (banner chiều cao cố định trên mobile), nút đè chữ:
  `spill` / `overlap` mức high trong `ux_hygiene`, được đo cả với section kế bên; `--fix` cho khung tự
  giãn theo nội dung (giữ chiều cao thiết kế làm min-height).
- Lỗi UX/UI sơ đẳng (chữ dính lề, chữ dính mép nền, khung chạm mép bị cắt, 1 chữ rơi xuống dòng cuối,
  căn đều cột hẹp, chữ quá nhỏ/dòng quá sát) thuộc gate `ux_hygiene` → `--fix` tự sửa; không được coi là
  "giống REF" để bỏ qua, trừ khi REF có đúng lỗi đó (cố ý, rất hiếm).
- Gate `quality` (font dự phòng, ảnh mờ/méo, tương phản tụt so với REF) là một phần của PASS.
  Font dự phòng phải sửa ĐẦU TIÊN (nạp đúng font + subset tiếng Việt) rồi mới chỉnh cỡ chữ.
- Nội dung động (ngày giờ, bộ đếm, slider tự chạy, nội dung ngẫu nhiên) → `--mask` cùng danh sách cho
  REF và DEV; không dùng `--hide` (làm mất khung) và không nới sai số để lờ nó đi.
- Hover của link/nút và các độ rộng trung gian (1280/1024/768/414) là một phần của PASS:
  sai hover hoặc tràn/đè/cắt chữ ở màn trung gian đều là FAIL.
- So sánh theo tầng, áp dụng mọi website (không có quy tắc riêng cho footer/menu/card):
  khung → sắp xếp khối (vùng nào bị dời/thu nhỏ, số cột trên một hàng, thứ tự, căn lề, thụt lề) → kích thước/khoảng cách
  → chữ → màu/đồ họa. Sửa tầng cao nhất bị khác trước. Lỗi mới lọt → bổ sung phép đo chung cho
  tầng đó + ca test trung tính, không thêm quy tắc riêng.
- Tolerance is fixed: geometry ±2px, font-size ±0.5px, colour ΔE ≤ 3. Never widen it to finish.
- Every section is measured at desktop (1440) AND mobile (375); add 768 when REF has a tablet layout.
- QA is a closed loop: measure → structural actions → `--fix` → apply → final measure → repeat.
  FAIL is an intermediate state, never a completion.
- Structure before CSS: MISSING / EXTRA / TEXT CONTENT / WRONG IMAGE / ICON SHAPE / state
  issues are fixed in markup (native Flatsome elements) first. CSS fixes come from
  `verified-patch.css`, which was injection-tested on DEV — do not hand-invent values.
- Prefer Flatsome element settings (Section padding, Col padding, Gap height, Banner height,
  Image width…) when the report lists them; remaining CSS goes to the child theme, scoped to
  the section class, already wrapped in Flatsome breakpoints.
- DEV sections need a stable class (`[section class="clone-xxx"]`); never target
  `#section_123456` ids.
- Evidence folders and REF captures are immutable during repair. Never edit or regenerate
  them to make DEV pass; reuse REF with `--ref-from`.
- Report to the user with clickable links per section: `parity-report.md`,
  `compare-1440.png`, `compare-375.png`, and the before/after issue counts.
- Two `--fix` rounds that keep failing on the same element → the element choice is wrong:
  rebuild it natively instead of stacking CSS.

- **Icon Font & Pseudo-element Integrity Gate**: Quét mọi phần tử icon (`i`, `span`, `[class*="icon"]`, `ua-icon`, `fa-`). Bắt buộc `getComputedStyle(el, '::before').content` phải khác `none` / `""` và font family tương ứng phải nạp thành công (200 OK). Icon không được rỗng ruột hoặc hiển thị chấm tròn trơn do thiếu glyph.
- **Internal Subcontainer Scrollbar Gate (Mobile & Desktop)**: Quét toàn bộ DOM con (trừ `html`/`body`). Nếu bất kỳ container con nào (nhất là cột ảnh hồ sơ bác sĩ/nhân sự/sản phẩm) có `overflow-y: auto/scroll` và `scrollHeight > clientHeight + 5px` thì coi là FAIL; bắt buộc khung phải tự co giãn (`height: auto !important; max-height: none !important; overflow: visible !important`).
- **Mobile Asymmetry / Card Margin Gate**: Bắt buộc mọi card/khối nội dung full-width trên mobile (375px) phải có lề cân bằng đối xứng: `|left - (viewportWidth - right)| <= 5px`. Nghiêm cấm tình trạng lệch lề (ví dụ lề trái 20px còn lề phải 0px chạm sát mép màn hình).
- **Component Spatial Layout Gate (Icon vs Title)**: Với các khối info-list/callout có icon đi kèm tiêu đề, bắt buộc giữ cấu trúc hàng ngang (`icon.x < title.x` và `|icon.y - title.y| < 50px`), không để khoảng trắng inline-block hoặc thiếu flexbox đẩy tiêu đề rớt xuống dưới icon.
- **Carousel JS Uninitialized Fallback Gate**: Với các markup slider/carousel từ page builder cũ (UABB, Elementor) khi chuyển sang theme mới chưa nạp slick JS, cấm ép `overflow-x: auto` dạng 1 hàng gây scroll trap (3000px+). Bắt buộc cung cấp responsive grid fallback (`:not(.slick-slider) { display: flex; flex-wrap: wrap; overflow: visible; }`) để hiển thị lưới gọn gàng và không sinh thanh cuộn ngang nội bộ.
