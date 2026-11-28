# Visual Clone Suite v11 — Tổng quan

Plugin cho Antigravity để clone giao diện (website gốc, ảnh chụp hoặc Figma) sang
WordPress + Flatsome UX Builder **bằng element native**, rồi đo và sửa cho đến khi bản dev
giống bản gốc trong sai số cho phép. Tài liệu này là quy trình chung, áp dụng cho mọi site;
mọi số liệu cụ thể (selector, màu, kích thước, nội dung) thuộc về từng dự án, không ghi vào plugin.

## 0. Chạy cả trang

```text
page_parity.py --ref-url <REF> --ref-root main --dev-url <DEV> --out .visual-clone/qa/<trang> [--fix]
```

Tự chia trang thành section, ghép REF↔DEV (báo section thiếu/thừa), chạy QA từng section,
khóa REF ở lần đầu, ghi lịch sử mỗi lần chạy (`loop-state.json`) và đánh dấu section
**STALLED** khi 3 lần liền không giảm lỗi → áp patch nếu chưa áp; nếu đã áp mà vẫn lặp lại thì
dựng lại element bằng element native khác.

## 1. Quy trình chuẩn

```text
1. Phân tích REF     → ref_to_flatsome.py analyze  (REF là website)
                       hoặc tự viết blueprint.json  (REF là ảnh / Figma) → emit
2. Dựng trang         → upload asset → assets (thay {{asset:key}} bằng ID media)
                       → lint_ux_builder.py --blueprint  (0 lỗi mới được lưu)
                       → lưu vào trang, lint lại post_content đã lưu
3. Đo                 → section_parity.py  (desktop + mobile, ±2px)
4. Sửa                → làm các việc cấu trúc trong báo cáo trước
                       → section_parity.py --fix → áp verified-patch.css
5. Đo lại → lặp 3–4 cho đến khi PASS
6. Chứng nhận         → gatekeeper.py → qa-pass-certificate.json
```

Agent chỉ được kết thúc khi có certificate từ gatekeeper, hoặc BLOCKED với lý do cụ thể.

## 2. Công cụ

| Công cụ | Vị trí | Việc làm |
|---|---|---|
| `ref_to_flatsome.py` | `skills/flatsome-architect/scripts` | REF → blueprint → shortcode UX Builder native |
| `lint_ux_builder.py` | `skills/flatsome-architect/scripts` | Chặn raw HTML, lồng section sai, card tự ghép, thiếu element so với blueprint |
| `section_parity.py` | `skills/visual-qa-autofix/scripts` | So REF vs DEV theo node + thuộc tính CSS + ảnh; `--fix` sinh CSS đã kiểm chứng (cả khi REF là ảnh Figma) |
| `page_parity.py` | `skills/visual-qa-autofix/scripts` | Vòng lặp cả trang có trí nhớ: ghép section, báo thiếu/thừa, phát hiện STALLED |
| `image_diff.py` | `skills/visual-qa-autofix/scripts` | So 2 ảnh bất kỳ theo cảm nhận mắt người (dùng bên trong section_parity, hoặc chạy riêng) |
| `gatekeeper.py` | `skills/visual-qa-autofix/scripts` | Tính lại kết quả từ bằng chứng đã khóa SHA-256, cấp certificate |
| `run_selftest_*.py` | hai thư mục trên | Chứng minh công cụ chạy đúng trên máy hiện tại |

Yêu cầu: Python 3.10+, `pip install playwright opencv-python numpy pillow`, Chrome/Edge
(hoặc `python -m playwright install chromium`).

## 3. Nguyên tắc chọn element Flatsome

| Thấy trên REF | Dùng |
|---|---|
| Dải full-width (nền riêng) | một `[section]` — không lồng, không mỗi card một section |
| Các khối nằm ngang | `[row]` + `[col span]` (+ `span__sm`, `span__md`); row trong col = `[row_inner]` |
| Khung card (nền, bo góc, bóng) | thuộc tính của `[col]`: `bg_color bg_radius depth padding` |
| Icon nhỏ + tiêu đề + mô tả | `[featured_box]` (Icon Box) |
| Ảnh lớn + tiêu đề/mô tả | `[ux_image_box]` (Image Box) |
| Nút / CTA | `[button]` |
| Nhóm nút/icon cùng dòng | `[ux_stack]` |
| Chữ đè lên ảnh nền | `[ux_banner]` + `[text_box]` |
| FAQ / tab / carousel | `[accordion]` / `[tabgroup]` / `[ux_slider]` |
| Danh sách bài viết / sản phẩm | `[blog_posts]` / `[ux_products]` (động, không chép HTML) |
| Form | `[contact-form-7]` |
| Bản đồ, widget bên thứ ba | `[ux_html]` kèm `<!-- vcs-exception: lý do -->` (ngoại lệ duy nhất) |

Chi tiết thuộc tính: `skills/flatsome-architect/references/37-ref-to-ux-conversion.md`.

## 4. Tiêu chí giống nhau (PASS)

Mục tiêu: **mắt thường không phân biệt được** REF và DEV (không đòi 100% pixel, vì Figma và
Chrome vẽ chữ khác nhau, mã nguồn khác nhau).

- Hình học: lệch ≤ 2px; cỡ chữ ≤ 0.5px; màu ΔE ≤ 3.
- Không thiếu/thừa element, đúng nội dung chữ, đúng ảnh/icon, đúng trạng thái (accordion, tab).
- Đủ breakpoint desktop và mobile; không tràn ngang; không ảnh lỗi.
- Gate `visual` (so ảnh theo cảm nhận) phải PASS.
- Hover của link/nút giống REF (màu, nền, viền, bóng, transform, gạch chân).
- Ở các độ rộng trung gian 1280/1024/768/414: không tràn ngang, không chữ đè/bị cắt, không ảnh méo.
- Gate `ux_hygiene` PASS: lỗi UX/UI sơ đẳng do DEV tự sinh ra thì công cụ tự sửa, không cần REF chỉ ra.
  Gồm: chữ dính mép màn hình (cần ≥ 10px, mobile nên 15px), chữ dính sát mép nền của chính khối chứa nó
  (pill, nút, badge), khung bo góc/có viền chạm mép màn hình bị cắt, 1 chữ rơi xuống dòng cuối, căn đều
  trong cột hẹp, chữ quá nhỏ hoặc dòng quá sát, **nội dung tràn khỏi section (đè lên section dưới), nút/chữ
  đè lên nhau** (đo cả với section kế bên). Chỉ bỏ qua khi bản gốc cũng có đúng lỗi đó ở cùng đoạn
  chữ (cố ý, rất hiếm). Giá trị đo được từ REF luôn được ưu tiên. Xem `skills/visual-qa-autofix/references/ux-ui-baseline.md`.
- Gate `quality` PASS: không bị font dự phòng (font chưa nạp thì mọi số đo cỡ chữ đều sai, nên nạp font trước),
  ảnh không bị phóng to quá ×1.25 (mờ) hay bị kéo méo, chữ không kém tương phản hơn REF.
- Nội dung thay đổi theo thời gian (ngày giờ, bộ đếm, testimonial ngẫu nhiên, slider tự chạy): dùng
  `--mask` cho cả 2 bên; khung của nó vẫn được so, chỉ bỏ qua nội dung. Video tự dừng ở khung đầu.
- Không nới sai số, không sửa bằng chứng, không tự viết kết quả PASS.

### Nguyên tắc so sánh tổng quát (áp dụng cho mọi website)

Mỗi website một khác, nên QA **không có quy tắc riêng cho từng loại khối** (footer, menu, card…).
Mọi so sánh đi theo cùng một thứ tự tầng, từ tổng thể xuống chi tiết. Báo tầng **cao nhất** bị
khác trước; khác biệt ở tầng thấp hơn thường chỉ là hệ quả của nó.

| Tầng | Câu hỏi | Ví dụ lỗi (bất kỳ section nào) |
|---|---|---|
| 1. Khung | Có so đúng vùng không? Cùng tỉ lệ chưa? | ảnh có nền canvas bao quanh, ảnh chụp cả cửa sổ trình duyệt (thanh tab, địa chỉ, bookmark, thanh cuộn), zoom khác, dính header/section khác |
| 2. Sắp xếp | Mỗi phần của REF nằm ở đâu, to bằng bao nhiêu trong DEV; có những khối nào, **bao nhiêu khối cạnh nhau trên một hàng**, thứ tự, căn trái/giữa/phải, thụt lề so với khối phía trên | cả cột nội dung bị dời sang giữa, ảnh minh họa chỉ còn 60% kích thước, cột thứ 3 tụt xuống hàng dưới, 4 card thành 3+1, hai khối đổi chỗ, danh sách thụt vào so với tiêu đề, khối căn giữa thay vì căn trái |
| 3. Kích thước & khoảng cách | Khối to/nhỏ, khoảng cách giữa các khối | padding section, gap giữa khối, chiều cao |
| 4. Chữ | Cỡ, đậm, màu, xuống dòng, căn lề | chữ to hơn 1–2px, nhạt hơn, căn đều thay vì căn trái |
| 5. Đồ họa & màu | Nền, viền, bo góc, bóng, icon, ảnh, họa tiết | thiếu họa tiết mờ, khung không bo góc, sai màu nền |

"Khối" là bất kỳ nhóm nội dung nào: một tiêu đề cùng các dòng bên dưới, một ảnh, một icon,
một nút, một card. Khối được ghép REF↔DEV theo **hình dạng** (số dòng, tỉ lệ độ rộng từng dòng,
tổng số ký tự, tỉ lệ khung), không theo vị trí. Nhờ vậy vẫn nhận ra một khối đã dời chỗ, kể cả
khi nó xuống dòng khác đi. Trong các khối trông giống hệt nhau, khối ở vị trí tương ứng được ưu tiên.

Định nghĩa dùng chung:
- **Cạnh nhau** = dòng đầu chồng nhau theo chiều dọc và hai khối không chồng nhau theo chiều ngang.
- **Xếp chồng** = một khối bắt đầu bên dưới đáy khối kia.
- **Tụt cột** = cạnh nhau ở REF nhưng xếp chồng ở DEV (và ngược lại).
- **Thụt lề** = độ lệch trái so với khối ngay phía trên khác nhau giữa REF và DEV.

Khi gặp một kiểu sai mới mà tool không báo, **không thêm quy tắc cho riêng trường hợp đó**. Hãy
xác định nó thuộc tầng nào ở bảng trên, rồi bổ sung phép đo **chung** cho tầng đó, kèm một ca test
dùng nội dung trung tính.

### Đọc CSS trong browser (CSS-used), không chỉ chụp ảnh

Khi REF là website (live), engine mở cả REF và DEV trong browser để lấy **toàn bộ rule CSS đang áp lên section**,
giống tiện ích CSS Used nhưng đầy đủ hơn. Kết quả gồm:
- rule từ mọi stylesheet, kể cả CDN khác domain;
- rule bọc trong `@media`, `@supports`, `@layer`;
- các trạng thái `:hover` và pseudo-element `::before`;
- rule kế thừa từ body và `:root`, cùng các biến `--var` đang dùng;
- `@font-face` và `@keyframes` đang được dùng.

Với mỗi thuộc tính bị lệch, báo cáo ghi **rule thắng** ở REF và ở DEV. Ví dụ: "REF `.card img { object-fit: cover }`,
DEV `.img-inner img { object-fit: fill }`". Nhờ vậy AI sửa đúng chỗ, như setting UX Builder hoặc rule của theme,
thay vì chồng thêm CSS. File `ref-css-used-<w>.css` và `dev-css-used-<w>.css` nằm cạnh báo cáo, và mỗi dòng trong
patch có chú thích rule gốc của REF.

### Kiểm thử chính QA (mutation sweep)

`run_mutation_sweep.py` tạo các sai lệch nhìn thấy được trên trang mẫu trung tính: chữ, màu, khoảng cách, bo góc,
bóng, ảnh, căn lề, nội dung, bố cục. Mỗi sai lệch được thử cả ở dạng chụp cùng trình duyệt lẫn dạng **ảnh chụp thật**
(màn hình 125%, JPEG chất lượng khác nhau ở mỗi bên). Có thêm kịch bản **6 lỗi cùng lúc** như một bản clone thật.

Tiêu chí đạt khá chặt:
- mỗi lỗi phải được báo ở mức medium/high **đúng chỗ**;
- cặp ảnh giống nhau không được báo sai.

Khi gặp kiểu lỗi mới bị lọt, thêm nó vào sweep trước rồi mới sửa engine.

### Các kỹ thuật phát hiện hai ảnh khác nhau (image_diff.py)

| Kỹ thuật | Bắt được |
|---|---|
| Tách khung khỏi nền canvas + chuẩn hóa tỉ lệ | ảnh chụp có nền Figma/màn hình bao quanh, zoom khác nhau (cả tỉ lệ lẻ), ảnh @2x/@3x; đo bo góc khung |
| Ghép điểm đặc trưng (SIFT + RANSAC) giữa REF và DEV (tầng 2) | mỗi vùng của REF nằm ở đâu trong DEV và to bằng bao nhiêu: ảnh/khối bị thu nhỏ hay phóng to (`region_scaled` ×0.59), cả cột bị dời ngang (`region_moved` +491px, căn giữa thay vì căn trái). Chạy được với ảnh chụp, hình minh họa và chữ, không phụ thuộc việc tách khối |
| Độ nét (phương sai Laplacian trên vùng đã ghép) | ảnh ở DEV mờ hơn REF: thumbnail bị phóng to, chọn sai cỡ ảnh WordPress, filter, nén quá tay (`image_blurry`) |
| Kiểm tại chỗ (veto) | loại báo sai do ghép nhầm dòng/khối giống nhau hoặc nhiễu JPEG: tại đúng vị trí đó REF và DEV không khác pixel/cạnh |
| Tông mềm (làm mờ + lặp lại) | bóng đổ, lớp phủ, độ mờ, gradient, màu viền mảnh, bo góc lặp ở nhiều thẻ, kể cả trên ảnh JPEG |
| Hệ quả theo không gian | lỗi bố cục chỉ hạ mức các lỗi nằm trong hàng bị đổi hoặc lỗi vị trí bên dưới nó; lỗi độc lập ở chỗ khác vẫn giữ mức |
| Bỏ giao diện trình duyệt | thanh tab, thanh địa chỉ (URL khác nhau), bookmark, thanh cuộn không bị tính là khác nhau; không bao giờ cắt header của trang |
| So sắp xếp khối (tầng 2) | số khối cạnh nhau trên một hàng (cột tụt), khối đổi chỗ, thụt lề, căn lề của cả khối |
| Căn chỉnh từng dải nội dung | lệch khoảng cách (báo 1 lần kèm số px cần thêm/bớt), ảnh dính header/section khác |
| Màu theo cảm nhận (ΔE Lab, chịu lệch ±2px) | sai màu nền, màu khối, tông section |
| Đường nét (edge) | thiếu/thừa icon, viền, họa tiết mờ, pattern nền |
| SSIM cục bộ | thay đổi cấu trúc trong một vùng |
| Đo chữ không cần OCR | cỡ chữ, độ đậm, màu chữ, letter-spacing, số dòng (xuống dòng), căn đều/trái/giữa |
| Hình nhỏ lặp lại | bo góc, icon nhỏ, bullet khác ở nhiều card |
| Nhận biết ảnh chụp (từ DOM) | bỏ qua sai khác do resample; báo khi sai ảnh/sai crop |

Báo cáo luôn mở đầu bằng mục **Main differences**: tối đa 6 khác biệt lớn nhất (vùng lớn nhất trước). Sửa các mục đó trước; các dòng low có ghi "consequence" thường tự hết sau khi sửa.

Chữ được so bằng số đo chứ không so pixel, nên chênh lệch khử răng cưa giữa Figma và Chrome
không gây báo sai. Kết quả xếp theo thứ tự sửa và gộp lỗi lặp ("ở 4 chỗ").

## 5. Thứ tự sửa lỗi

1. Chụp/đo sai (ảnh lỗi, font chưa tải, tràn ngang) → sửa môi trường.
2. Cấu trúc (thiếu/thừa element, sai chữ, sai ảnh, sai element native) → sửa trong UX Builder / blueprint.
3. Khoảng cách, cỡ chữ, màu → dùng `verified-patch.css`; mục nào được gợi ý thì đặt bằng
   thuộc tính element Flatsome (padding section/col, chiều cao gap/banner…), phần còn lại vào
   CSS child theme, scope theo class section.
4. Hai lần `--fix` vẫn lỗi ở cùng element → đổi element/dựng lại, không chồng CSS.

## 6. Quy ước cho mọi dự án

- Mỗi section dev có class cố định `clone-<tên>`; không dùng id ngẫu nhiên `#section_123…`.
- Bằng chứng và cấu hình riêng của dự án nằm trong `.visual-clone/` của dự án đó.
- Không sửa theme cha Flatsome; CSS/PHP lâu dài đặt trong child theme hoặc plugin riêng.
